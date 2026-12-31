
import logging

from django.db import transaction
from django.utils import timezone

from apps.payments import gateway

from .models import (
    ResaleListing,
    ResalePurchase,
    ResalePayment,
    ResaleRefund,
)
from apps.bookings.models import Booking, BookingSeat
from apps.shows.models import ShowSeat
from datetime import timedelta

logger = logging.getLogger(__name__)


class ResaleError(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.message = message
        self.status = status


def create_purchase_order(user, listing_id):

    with transaction.atomic():

        try:
            listing = (
                ResaleListing.objects
                .select_for_update()
                .select_related(
                    "seller",
                    "booking_seat__booking",
                    "booking_seat__booking__show",
                    "booking_seat__booking__show__event",
                    "booking_seat__show_seat",
                )
                .get(pk=listing_id)
            )
        except ResaleListing.DoesNotExist:
            raise ResaleError("Ticket listing not found.", 404)

        if listing.seller_id == user.id:
            raise ResaleError("You cannot buy your own ticket.", 403)

        if listing.status != ResaleListing.Status.ACTIVE:
            raise ResaleError("This ticket is no longer available.", 409)

        ticket = listing.booking_seat
        booking = ticket.booking
        show = booking.show

        if (
            not ticket.is_active
            or booking.status != "CONFIRMED"
            or ticket.show_seat.status != "BOOKED"
        ):
            raise ResaleError("This ticket is no longer valid.", 409)

        if (
            not show.event_id
            or not show.event.is_published
            or not show.event.allow_resale
            or show.start_time <= timezone.now()
        ):
            raise ResaleError("This event is not available for resale.", 409)

        amount = listing.resale_price

        purchase = ResalePurchase.objects.create(
            listing=listing,
            buyer=user,
            amount=amount,
        )

        try:
            order = gateway.create_order(
                int(amount * 100),
                f"resale_{purchase.id}",
                {
                    "purchase_id": str(purchase.id),
                    "listing_id": str(listing.id),
                },
            )
        except gateway.GatewayError as error:
            logger.error("Resale order creation failed: %s", error)
            raise ResaleError(
                "Payment service is unavailable. Try again shortly.",
                502,
            )

        payment = ResalePayment.objects.create(
            purchase=purchase,
            razorpay_order_id=order["id"],
            amount=amount,
        )

    return payment



def refund_resale_payment(payment_id):
    """
    Request a full refund for a resale payment.
    REFUND_PENDING is retained when the gateway outcome is uncertain.
    Such payments require reconciliation before another refund attempt.
    """

    with transaction.atomic():
        try:
            payment = (
                ResalePayment.objects
                .select_for_update()
                .get(pk=payment_id)
            )
        except ResalePayment.DoesNotExist:
            raise ResaleError("Resale payment not found.", 404)

        if payment.status == ResalePayment.Status.REFUNDED:
            return payment

        if payment.status == ResalePayment.Status.REFUND_PENDING:
            return payment

        if payment.status != ResalePayment.Status.PAID:
            raise ResaleError(
                "Only paid resale payments can be refunded.",
                409,
            )

        if not payment.razorpay_payment_id:
            raise ResaleError(
                "Razorpay payment ID is missing.",
                409,
            )

        # Prevent another automatic refund request.
        payment.status = ResalePayment.Status.REFUND_PENDING
        payment.save(update_fields=["status"])

    try:
        data = gateway.refund(
            payment.razorpay_payment_id,
            payment.amount_paise,
            {
                "resale_payment_id": str(payment.id),
                "purchase_id": str(payment.purchase_id),
            },
        )

    except gateway.GatewayError as error:
        logger.error(
            "Resale refund failed or is uncertain for payment %s: %s",
            payment.id,
            error,
        )
        return payment

    with transaction.atomic():
        payment = (
            ResalePayment.objects
            .select_for_update()
            .get(pk=payment_id)
        )

        ResaleRefund.objects.create(
            payment=payment,
            razorpay_refund_id=data["id"],
            amount=payment.amount,
        )

        payment.status = ResalePayment.Status.REFUNDED
        payment.save(update_fields=["status"])

    return payment



def complete_resale_purchase(order_id, payment_id, paid_paise=None):
    # Step 1: Persist the captured payment independently.
    with transaction.atomic():
        try:
            payment = (
                ResalePayment.objects
                .select_for_update()
                .select_related("purchase")
                .get(razorpay_order_id=order_id)
            )
        except ResalePayment.DoesNotExist:
            raise ResaleError("Resale payment not found.", 404)

        purchase = ResalePurchase.objects.select_for_update().get(
            pk=payment.purchase_id
        )

        if payment.status in (
            ResalePayment.Status.REFUND_PENDING,
            ResalePayment.Status.REFUNDED,
        ):
            return payment

        if paid_paise is not None and paid_paise != payment.amount_paise:
            raise ResaleError("Payment amount mismatch.", 400)

        if payment.status == ResalePayment.Status.PAID:
            if payment.razorpay_payment_id != payment_id:
                raise ResaleError("Payment ID mismatch.", 400)

            if purchase.status == ResalePurchase.Status.COMPLETED:
                return payment

        elif payment.status == ResalePayment.Status.CREATED:
            payment.razorpay_payment_id = payment_id
            payment.status = ResalePayment.Status.PAID
            payment.paid_at = timezone.now()
            payment.save(
                update_fields=[
                    "razorpay_payment_id",
                    "status",
                    "paid_at",
                ]
            )
        else:
            raise ResaleError("Payment cannot be completed.", 409)

        if purchase.status == ResalePurchase.Status.FAILED:
            should_refund = True
        elif purchase.status == ResalePurchase.Status.PENDING:
            should_refund = False
        else:
            raise ResaleError("Invalid purchase status.", 409)

    # A previous attempt may have failed before its refund was requested.
    if should_refund:
        return refund_resale_payment(payment.id)

    # Step 2: Transfer the ticket in a separate transaction.
    try:
        with transaction.atomic():
            payment = (
                ResalePayment.objects
                .select_for_update()
                .get(pk=payment.id)
            )

            purchase = (
                ResalePurchase.objects
                .select_for_update()
                .get(pk=payment.purchase_id)
            )

            listing = (
                ResaleListing.objects
                .select_for_update()
                .get(pk=purchase.listing_id)
            )

            if purchase.status == ResalePurchase.Status.COMPLETED:
                return payment

            if purchase.status != ResalePurchase.Status.PENDING:
                raise ResaleError("Purchase is no longer pending.", 409)

            if listing.status != ResaleListing.Status.ACTIVE:
                raise ResaleError("Ticket is no longer available.", 409)

            if listing.seller_id == purchase.buyer_id:
                raise ResaleError("Invalid ticket buyer.", 400)

            seller_ticket = (
                BookingSeat.objects
                .select_for_update()
                .select_related("booking__show__event", "show_seat")
                .get(pk=listing.booking_seat_id)
            )

            original_booking = seller_ticket.booking
            show = original_booking.show

            show_seat = (
                ShowSeat.objects
                .select_for_update()
                .get(pk=seller_ticket.show_seat_id)
            )

            if (
                not seller_ticket.is_active
                or original_booking.status != Booking.Status.CONFIRMED
                or show_seat.status != ShowSeat.Status.BOOKED
            ):
                raise ResaleError("Original ticket is no longer valid.", 409)

            if (
                show.start_time <= timezone.now()
                or not show.event_id
                or not show.event.is_published
                or not show.event.allow_resale
            ):
                raise ResaleError("This event is no longer available for resale.", 409)

            # Preserve the seller's booking history.
            seller_ticket.is_active = False
            seller_ticket.save(update_fields=["is_active"])

            # Create the buyer's confirmed booking.
            buyer_booking = Booking.objects.create(
                user=purchase.buyer,
                show=show,
                status=Booking.Status.CONFIRMED,
                total_amount=purchase.amount,
                expires_at=show.start_time,
            )

            BookingSeat.objects.create(
                booking=buyer_booking,
                show_seat=show_seat,
                price=purchase.amount,
                is_active=True,
            )

            listing.status = ResaleListing.Status.SOLD
            listing.save(update_fields=["status", "updated_at"])

            purchase.status = ResalePurchase.Status.COMPLETED
            purchase.completed_at = timezone.now()
            purchase.save(update_fields=["status", "completed_at"])

    except ResaleError as error:
        logger.error(
            "Resale transfer failed for payment %s: %s",
            payment.id,
            error.message,
        )

        # Step 3: Record failure, then request the refund.
        with transaction.atomic():
            purchase = (
                ResalePurchase.objects
                .select_for_update()
                .get(pk=payment.purchase_id)
            )

            if purchase.status == ResalePurchase.Status.PENDING:
                purchase.status = ResalePurchase.Status.FAILED
                purchase.save(update_fields=["status"])

        return refund_resale_payment(payment.id)

    payment.refresh_from_db()
    return payment

