
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.db.models import Q
from django.views.decorators.http import require_POST

from apps.bookings.models import BookingSeat
from .models import ResaleListing
from decimal import Decimal, InvalidOperation

from django.conf import settings
from rest_framework import serializers, status
from rest_framework.authentication import SessionAuthentication
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.authentication import JWTAuthentication

from apps.payments import gateway
from . import services
from .models import ResalePayment


@login_required
def create_resale_listing(request, booking_seat_id):
    if request.method != "POST":
        return redirect("my-bookings")

    booking_seat = get_object_or_404(
        BookingSeat.objects.select_related(
            "booking",
            "booking__show",
            "booking__show__event",
            "booking__show__movie",
            "show_seat",
        ),
        id=booking_seat_id,
        booking__user=request.user,
    )

    booking = booking_seat.booking
    show = booking.show

    if booking.status != "CONFIRMED" or not booking_seat.is_active:
        messages.error(request, "This ticket is not eligible for resale.")
        return redirect("my-bookings")

    # Check whether this is an eligible event or movie.
    if show.event_id:
        if not show.event.allow_resale:
            messages.error(request, "This event does not allow resale.")
            return redirect("my-bookings")

    elif show.movie_id:
        if not show.movie.allow_resale:
            messages.error(request, "This movie does not allow resale.")
            return redirect("my-bookings")

    else:
        messages.error(request, "This show is not eligible for resale.")
        return redirect("my-bookings")

    if show.start_time <= timezone.now():
        messages.error(request, "This show has already started.")
        return redirect("my-bookings")

    if booking_seat.show_seat.status != "BOOKED":
        messages.error(request, "This seat is not currently booked.")
        return redirect("my-bookings")

    if ResaleListing.objects.filter(
        booking_seat=booking_seat,
        status=ResaleListing.Status.ACTIVE,
    ).exists():
        messages.error(request, "This ticket is already listed.")
        return redirect("my-bookings")

    try:
        resale_price = Decimal(
            request.POST.get("resale_price", "").strip()
        )

        if (
            not resale_price.is_finite()
            or resale_price <= 0
            or resale_price > Decimal("999999.99")
            or resale_price.as_tuple().exponent < -2
        ):
            raise InvalidOperation

    except (InvalidOperation, ValueError, AttributeError):
        messages.error(
            request,
            "Enter a valid resale price with up to two decimal places."
        )
        return redirect("my-bookings")

    ResaleListing.objects.create(
        seller=request.user,
        booking_seat=booking_seat,
        resale_price=resale_price,
    )

    messages.success(
        request,
        "Your ticket has been listed successfully!"
    )

    return redirect("resale-marketplace")

@login_required
@require_POST
def update_resale_price(request, listing_id):
    listing = get_object_or_404(
        ResaleListing,
        id=listing_id,
        seller=request.user,
        status=ResaleListing.Status.ACTIVE,
    )

    try:
        new_price = Decimal(
            request.POST.get("resale_price", "").strip()
        )

        if (
            not new_price.is_finite()
            or new_price <= 0
            or new_price > Decimal("999999.99")
            or new_price.as_tuple().exponent < -2
        ):
            raise InvalidOperation

    except (InvalidOperation, ValueError, AttributeError):
        messages.error(request, "Enter a valid resale price.")
        return redirect("resale-marketplace")

    listing.resale_price = new_price
    listing.save(update_fields=["resale_price", "updated_at"])

    messages.success(request, "Resale price updated successfully!")
    return redirect("resale-marketplace")



def resale_marketplace(request):
    now = timezone.now()

    listings = (
        ResaleListing.objects
        .filter(
            status=ResaleListing.Status.ACTIVE,
            booking_seat__is_active=True,
            booking_seat__booking__status="CONFIRMED",
            booking_seat__show_seat__status="BOOKED",
            booking_seat__booking__show__start_time__gt=now,
        )
        .filter(
            Q(
                booking_seat__booking__show__event__is_published=True,
                booking_seat__booking__show__event__allow_resale=True,
            )
            |
            Q(
                booking_seat__booking__show__movie__allow_resale=True,
            )
        )
        .select_related(
            "seller",
            "booking_seat",
            "booking_seat__booking",
            "booking_seat__booking__show",
            "booking_seat__booking__show__event",
            "booking_seat__booking__show__movie",
            "booking_seat__booking__show__screen",
            "booking_seat__booking__show__screen__venue",
            "booking_seat__show_seat",
            "booking_seat__show_seat__seat",
            "booking_seat__show_seat__seat__category",
        )
        .order_by("booking_seat__booking__show__start_time")
    )

    if request.user.is_authenticated:
        my_listings = listings.filter(seller=request.user)
        available_listings = listings.exclude(seller=request.user)
    else:
        my_listings = listings.none()
        available_listings = listings

    return render(
        request,
        "resale/marketplace.html",
        {
            "my_listings": my_listings,
            "available_listings": available_listings,
        },
    )

@login_required
def resale_buy(request, listing_id):
    listing = get_object_or_404(
        ResaleListing.objects.select_related(
            "seller",
            "booking_seat",
            "booking_seat__booking",
            "booking_seat__booking__show",
            "booking_seat__booking__show__event",
            "booking_seat__booking__show__movie",
            "booking_seat__booking__show__screen",
            "booking_seat__booking__show__screen__venue",
            "booking_seat__show_seat",
            "booking_seat__show_seat__seat",
            "booking_seat__show_seat__seat__category",
        ),
        Q(
            booking_seat__booking__show__event__is_published=True,
            booking_seat__booking__show__event__allow_resale=True,
        )
        |
        Q(
            booking_seat__booking__show__movie__allow_resale=True,
        ),
        id=listing_id,
        status=ResaleListing.Status.ACTIVE,
        booking_seat__is_active=True,
        booking_seat__booking__status="CONFIRMED",
        booking_seat__show_seat__status="BOOKED",
        booking_seat__booking__show__start_time__gt=timezone.now(),
    )

    if listing.seller_id == request.user.id:
        messages.error(request, "You cannot purchase your own listing.")
        return redirect("resale-marketplace")

    return render(
        request,
        "resale/buy.html",
        {"listing": listing},
    )

@require_POST
def cancel_resale_listing(request, listing_id):
    updated = ResaleListing.objects.filter(
        id=listing_id,
        seller=request.user,
        status=ResaleListing.Status.ACTIVE,
    ).update(status=ResaleListing.Status.CANCELLED)

    if updated:
        messages.success(request, "Your listing was removed. The ticket is still yours.")
    else:
        messages.error(request, "This listing can no longer be cancelled.")
    return redirect("my-bookings")


class ResaleOrderInput(serializers.Serializer):
    listing_id = serializers.IntegerField(min_value=1)


class ResaleVerifyInput(serializers.Serializer):
    razorpay_order_id = serializers.CharField()
    razorpay_payment_id = serializers.CharField()
    razorpay_signature = serializers.CharField()


class CreateResaleOrderView(APIView):

    authentication_classes = [
        JWTAuthentication,
        SessionAuthentication,
    ]

    permission_classes = [IsAuthenticated]

    def post(self, request):

        data = ResaleOrderInput(data=request.data)
        data.is_valid(raise_exception=True)

        try:
            payment = services.create_purchase_order(
                request.user,
                data.validated_data["listing_id"],
            )
        except services.ResaleError as error:
            return Response(
                {"detail": error.message},
                status=error.status,
            )

        return Response({
            "purchase_id": payment.purchase_id,
            "order_id": payment.razorpay_order_id,
            "amount": payment.amount_paise,
            "currency": payment.currency,
            "key_id": settings.RAZORPAY_KEY_ID,
        })


class VerifyResalePaymentView(APIView):

    authentication_classes = [
        JWTAuthentication,
        SessionAuthentication,
    ]

    permission_classes = [IsAuthenticated]

    def post(self, request):

        data = ResaleVerifyInput(data=request.data)
        data.is_valid(raise_exception=True)

        values = data.validated_data

        payment = ResalePayment.objects.filter(
            razorpay_order_id=values["razorpay_order_id"],
            purchase__buyer=request.user,
        ).first()

        if payment is None:
            return Response(
                {"detail": "Resale order not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        if not gateway.verify_payment_signature(
            values["razorpay_order_id"],
            values["razorpay_payment_id"],
            values["razorpay_signature"],
        ):
            return Response(
                {"detail": "Invalid payment signature."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            payment = services.complete_resale_purchase(
                values["razorpay_order_id"],
                values["razorpay_payment_id"],
            )
        except services.ResaleError as error:
            return Response(
                {"detail": error.message},
                status=error.status,
            )

        payment.refresh_from_db()
        payment.purchase.refresh_from_db()

        return Response({
            "payment_status": payment.status,
            "purchase_status": payment.purchase.status,
            "message": "Ticket purchase completed.",
        })
