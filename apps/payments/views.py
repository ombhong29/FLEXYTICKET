
import json
from rest_framework.authentication import SessionAuthentication
from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.shortcuts import render, get_object_or_404
from django.http import Http404

from rest_framework import serializers, status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.authentication import JWTAuthentication

from apps.bookings.models import Booking

from . import gateway, services
from .models import Payment, WebhookEvent


class CreateOrderInput(serializers.Serializer):
    booking = serializers.IntegerField()

class RescheduleInput(serializers.Serializer):
    reschedule_id = serializers.IntegerField()

class VerifyInput(serializers.Serializer):
    razorpay_order_id = serializers.CharField()
    razorpay_payment_id = serializers.CharField()
    razorpay_signature = serializers.CharField()


class CreateOrderView(APIView):
    authentication_classes = [
        JWTAuthentication,
        SessionAuthentication,
    ]    
    permission_classes = [IsAuthenticated]

    def post(self, request):
        data = CreateOrderInput(data=request.data)
        data.is_valid(raise_exception=True)

        try:
            payment = services.create_order(
                request.user,
                data.validated_data["booking"]
            )
        except services.PaymentError as error:
            return Response(
                {"detail": error.message},
                status=error.status
            )

        return Response({
            "booking": payment.booking_id,
            "order_id": payment.razorpay_order_id,
            "amount": payment.amount_paise,
            "currency": payment.currency,
            "key_id": settings.RAZORPAY_KEY_ID,
        })

class ProcessRescheduleView(APIView):
    authentication_classes = [
        JWTAuthentication,
        SessionAuthentication,
    ]
    permission_classes = [IsAuthenticated]

    def post(self, request):
        data = RescheduleInput(data=request.data)
        data.is_valid(raise_exception=True)

        try:
            result = services.process_reschedule(
                request.user,
                data.validated_data["reschedule_id"]
            )
        except services.PaymentError as error:
            return Response(
                {"detail": error.message},
                status=error.status
            )

        if result["action"] == "PAYMENT_REQUIRED":
            payment = result["payment"]

            return Response({
                "action": "PAYMENT_REQUIRED",
                "reschedule_id": payment.reschedule_id,
                "order_id": payment.razorpay_order_id,
                "amount": payment.amount_paise,
                "currency": payment.currency,
                "key_id": settings.RAZORPAY_KEY_ID,
            })

        return Response(result)


class VerifyPaymentView(APIView):
    authentication_classes = [
        JWTAuthentication,
        SessionAuthentication,
    ]
    permission_classes = [IsAuthenticated]

    def post(self, request):
        data = VerifyInput(data=request.data)
        data.is_valid(raise_exception=True)

        d = data.validated_data

        # 1. Find the order belonging to the logged-in user.
        payment = Payment.objects.filter(
            razorpay_order_id=d["razorpay_order_id"],
            booking__user=request.user
        ).first()

        if payment is None:
            return Response(
                {"detail": "Order not found."},
                status=status.HTTP_404_NOT_FOUND
            )

        # 2. Verify Razorpay's payment signature.
        if not gateway.verify_payment_signature(
            d["razorpay_order_id"],
            d["razorpay_payment_id"],
            d["razorpay_signature"]
        ):
            return Response(
                {"detail": "Invalid payment signature."},
                status=status.HTTP_400_BAD_REQUEST
            )

        # 3. Retrieve payment details directly from Razorpay.
        try:
            razorpay_payment = gateway.get_payment(
                d["razorpay_payment_id"]
            )
        except gateway.GatewayError:
            return Response(
                {"detail": "Unable to verify payment with Razorpay. Please try again."},
                status=status.HTTP_502_BAD_GATEWAY
            )

        # 4. Validate the actual Razorpay payment details.
        if razorpay_payment.get("id") != d["razorpay_payment_id"]:
            return Response(
                {"detail": "Payment ID mismatch."},
                status=status.HTTP_400_BAD_REQUEST
            )

        if razorpay_payment.get("order_id") != payment.razorpay_order_id:
            return Response(
                {"detail": "Payment does not belong to this order."},
                status=status.HTTP_400_BAD_REQUEST
            )

        if razorpay_payment.get("status") != "captured":
            return Response(
                {"detail": "Payment has not been captured yet."},
                status=status.HTTP_400_BAD_REQUEST
            )

        razorpay_amount = razorpay_payment.get("amount")

        if razorpay_amount != payment.amount_paise:
            return Response(
                {"detail": "Payment amount mismatch."},
                status=status.HTTP_400_BAD_REQUEST
            )

        if razorpay_payment.get("currency") != payment.currency:
            return Response(
                {"detail": "Payment currency mismatch."},
                status=status.HTTP_400_BAD_REQUEST
            )

        # 5. Complete the booking/reschedule only after verification.
        try:
            payment = services.complete_payment(
                payment.razorpay_order_id,
                d["razorpay_payment_id"],
                paid_paise=razorpay_amount
            )
        except services.PaymentError as error:
            return Response(
                {"detail": error.message},
                status=error.status
            )

        payment.refresh_from_db()
        payment.booking.refresh_from_db()

        return Response({
            "payment_status": payment.status,
            "booking_status": payment.booking.status,
            "reschedule_id": payment.reschedule_id,
            "reschedule_status": (
                payment.reschedule.status
                if payment.reschedule_id
                else None
            ),
        })

class WebhookView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request):
        raw_body = request.body
        signature = request.headers.get("X-Razorpay-Signature", "")

        if not gateway.verify_webhook_signature(raw_body, signature):
            return Response(
                {"detail": "Bad signature."},
                status=status.HTTP_400_BAD_REQUEST
            )

        event_id = request.headers.get("X-Razorpay-Event-Id", "")

        if not event_id:
            return Response(
                {"detail": "Missing event id."},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            event = json.loads(raw_body)
        except ValueError:
            return Response(
                {"detail": "Bad JSON."},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            with transaction.atomic():
                _, created = WebhookEvent.objects.get_or_create(
                    event_id=event_id,
                    defaults={
                        "event_type": event.get("event", "")[:50]
                    }
                )

                if not created:
                    return Response({"detail": "Already handled."})

                if event.get("event") in ("payment.captured", "order.paid"):
                    entity = event["payload"]["payment"]["entity"]

                    services.complete_payment(
                        entity["order_id"],
                        entity["id"],
                        entity["amount"]
                    )

        except services.PaymentError as error:
            return Response(
                {"detail": error.message},
                status=error.status
            )
        except (KeyError, TypeError):
            return Response(
                {"detail": "Unexpected payload."},
                status=status.HTTP_400_BAD_REQUEST
            )

        return Response({"detail": "OK"})



@login_required
def checkout(request, booking_id):
    booking = get_object_or_404(
        Booking,
        id=booking_id,
        user=request.user
    )

    return render(request, "checkout.html", {
        "booking_id": booking.id,
        "key_id": settings.RAZORPAY_KEY_ID,
        "booking": booking,
    })

# def checkout(request, booking_id):
#     print("USER:", request.user)
#     print("AUTHENTICATED:", request.user.is_authenticated)
#     print("METHOD:", request.method)

#     booking = get_object_or_404(
#         Booking,
#         id=booking_id,
#         user=request.user
#     )

#     return render(request, "checkout.html", {
#         "booking_id": booking.id,
#         "key_id": settings.RAZORPAY_KEY_ID,
#         "booking": booking,
#     })
# def checkout(request, booking_id):
#     booking = get_object_or_404(
#         Booking,
#         id=booking_id,
#         user=request.user
#     )

#     return render(request, "checkout.html", {
#         "booking_id": booking.id,
#         "key_id": settings.RAZORPAY_KEY_ID,
#         "booking": booking,
#     })
