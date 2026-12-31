import logging

from django.db import transaction
from django.utils import timezone

from apps.bookings.models import Booking, RescheduleHistory
from apps.bookings.services import BookingError, confirm_booking, complete_reschedule

from . import gateway
from .models import Payment, Refund

logger = logging.getLogger(__name__)


def _after_commit(task, *args):  # NEW
    """Queue a background task only AFTER the database transaction is saved.
    robust=True: if the queue is down, log it instead of breaking the payment."""
    transaction.on_commit(lambda: task.delay(*args), robust=True)

class PaymentError(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.message, self.status = message, status


def create_order(user, booking_id):
    with transaction.atomic():
        try:  # lock the booking so two clicks cannot create two orders
            booking = Booking.objects.select_for_update().get(pk=booking_id, user=user)
        except Booking.DoesNotExist:
            raise PaymentError("Booking not found.", 404)
        if booking.status != Booking.Status.PENDING or booking.expires_at <= timezone.now():
            raise PaymentError("This booking is not waiting for payment.", 409)

        payment = Payment.objects.filter(booking=booking, status=Payment.Status.CREATED).first()
        if payment is None:
            amount_paise = int(booking.total_amount * 100)  # amount comes from OUR database
            try:
                order = gateway.create_order(amount_paise, f"booking_{booking.id}", {"booking_id": str(booking.id)})
            except gateway.GatewayError as error:
                logger.error("Order creation failed: %s", error)
                raise PaymentError("Payment service is unavailable. Try again shortly.", 502)
            
            order_id = order.get("id")
            order_amount = order.get("amount")
            order_currency = order.get("currency")

            if (
                not isinstance(order_id, str)
                or not order_id
                or order_amount != amount_paise
                or order_currency != "INR"
            ):
                logger.error(
                    "Invalid Razorpay order response for booking %s",
                    booking.id
                )
                raise PaymentError(
                    "Invalid response received from payment service.",
                    502
                )

            payment = Payment.objects.create(
                booking=booking,
                razorpay_order_id=order_id,
                amount=booking.total_amount
            )

    return payment

def create_reschedule_order(user, reschedule_id):
    with transaction.atomic():

        try:
            history = (
                RescheduleHistory.objects
                .select_for_update()
                .select_related("booking")
                .get(
                    pk=reschedule_id,
                    booking__user=user
                )
            )
        except RescheduleHistory.DoesNotExist:
            raise PaymentError("Reschedule request not found.", 404)

        if history.status != RescheduleHistory.Status.PENDING:
            raise PaymentError(
                "This reschedule request is no longer pending.",
                409
            )

        if not history.expires_at or history.expires_at <= timezone.now():
            raise PaymentError(
                "The reschedule request has expired.",
                409
            )

        if history.price_difference <= 0:
            raise PaymentError(
                "No additional payment is required.",
                400
            )

        payment = Payment.objects.filter(
            reschedule=history,
            status=Payment.Status.CREATED
        ).first()

        if payment is None:
            amount_paise = int(history.price_difference * 100)

            try:
                order = gateway.create_order(
                    amount_paise,
                    f"reschedule_{history.id}",
                    {
                        "booking_id": str(history.booking_id),
                        "reschedule_id": str(history.id)
                    }
                )
            except gateway.GatewayError as error:
                logger.error(
                    "Reschedule order creation failed: %s",
                    error
                )
                raise PaymentError(
                    "Payment service is unavailable. Try again shortly.",
                    502
                )

            
              
            order_id = order.get("id")
            order_amount = order.get("amount")
            order_currency = order.get("currency")

            if (
                not isinstance(order_id, str)
                or not order_id
                or order_amount != amount_paise
                or order_currency != "INR"
            ):
                logger.error(
                    "Invalid Razorpay order response for reschedule %s",
                    history.id
                )
                raise PaymentError(
                    "Invalid response received from payment service.",
                    502
                )

            payment = Payment.objects.create(
                booking=history.booking,
                reschedule=history,
                razorpay_order_id=order_id,
                amount=history.price_difference
            )



    return payment

def process_reschedule(user, reschedule_id):
    with transaction.atomic():
        try:
            history = (
                RescheduleHistory.objects
                .select_for_update()
                .select_related("booking")
                .get(
                    pk=reschedule_id,
                    booking__user=user
                )
            )
        except RescheduleHistory.DoesNotExist:
            raise PaymentError("Reschedule request not found.", 404)

        if history.status != RescheduleHistory.Status.PENDING:
            raise PaymentError("Reschedule request is not pending.", 409)

        if not history.expires_at or history.expires_at <= timezone.now():
            raise PaymentError("Reschedule request has expired.", 409)

        difference = history.price_difference

        if difference > 0:
            # Additional payment is required.
            return {
                "action": "PAYMENT_REQUIRED",
                "payment": create_reschedule_order(user, history.id)
            }

        if difference == 0:
            # No additional payment or refund is required.
            pass

        else:
            # A lower replacement price requires a partial refund.
            original_payment = Payment.objects.filter(
                booking=history.booking,
                reschedule__isnull=True,
                status=Payment.Status.PAID
            ).first()

            if not original_payment:
                raise PaymentError(
                    "Original payment not found for refund.",
                    409
                )

            refunded_payment = refund_payment(
                original_payment.id,
                abs(difference)
            )

            if refunded_payment.status == Payment.Status.REFUND_PENDING:
                raise PaymentError(
                    "Refund is pending. Reschedule has not been completed.",
                    409
                )

    try:
        complete_reschedule(history.id)
    except BookingError as error:
        raise PaymentError(error.message, error.status)

    return {
        "action": "COMPLETED",
        "booking_id": history.booking_id,
        "reschedule_id": history.id
    }


def complete_payment(order_id, payment_id, paid_paise=None):
    """Complete normal booking or reschedule payment safely."""

    with transaction.atomic():
        try:
            payment = (
                Payment.objects
                .select_for_update()
                .get(razorpay_order_id=order_id)
            )
        except Payment.DoesNotExist:
            raise PaymentError("Unknown order.", 404)

        # Validate the amount on every request, including retries.
        if (
            paid_paise is not None
            and paid_paise != payment.amount_paise
        ):
            logger.error(
                "Amount mismatch for %s: paid %s, expected %s",
                order_id,
                paid_paise,
                payment.amount_paise
            )
            raise PaymentError(
                "Paid amount does not match the order.",
                400
            )

        # Make repeated verification safe.
        if payment.status != Payment.Status.CREATED:
            if payment.razorpay_payment_id != payment_id:
                raise PaymentError(
                    "This order has already been processed with a different payment ID.",
                    409
                )

            return payment

        payment.razorpay_payment_id = payment_id
        payment.status = Payment.Status.PAID
        payment.paid_at = timezone.now()
        payment.save()

        try:
            if payment.reschedule_id:
                complete_reschedule(payment.reschedule_id)
            else:
                confirm_booking(payment.booking_id)

            completed = True

        except BookingError as error:
            logger.warning(
                "Payment %s could not complete its operation: %s",
                payment.id,
                error.message
            )
            completed = False

    # Refund outside the payment transaction.
    if not completed:
        refund_payment(payment.id)

    payment.refresh_from_db()
    return payment

def refund_payment(payment_id, refund_amount=None):
    """
    Refund a specified amount.
    If refund_amount is omitted, refund the full payment.
    """

    with transaction.atomic():
        payment = Payment.objects.select_for_update().get(pk=payment_id)

        if payment.status not in (
            Payment.Status.PAID,
            Payment.Status.REFUND_PENDING
        ):
            return payment

        amount = refund_amount if refund_amount is not None else payment.amount

        if amount <= 0:
            raise PaymentError("Refund amount must be greater than zero.")

        already_refunded = sum(
            (refund.amount for refund in payment.refunds.all()),
            start=payment.amount.__class__("0.00")
        )

        remaining = payment.amount - already_refunded

        if amount > remaining:
            raise PaymentError("Refund exceeds the remaining payment amount.")

        try:
            data = gateway.refund(
                payment.razorpay_payment_id,
                int(amount * 100),
                {"booking_id": str(payment.booking_id)}
            )

        except gateway.GatewayError as error:
            logger.error(
                "Refund failed for payment %s: %s",
                payment.id,
                error
            )

            payment.status = Payment.Status.REFUND_PENDING
            payment.save(update_fields=["status"])

            return payment

        Refund.objects.create(
            payment=payment,
            razorpay_refund_id=data["id"],
            amount=amount
        )

        total_refunded = already_refunded + amount

        if total_refunded >= payment.amount:
            payment.status = Payment.Status.REFUNDED
        else:
            payment.status = Payment.Status.PAID

        payment.save(update_fields=["status"])

    return payment

def refund_for_booking(booking):
    payment = Payment.objects.filter(booking=booking, status=Payment.Status.PAID).first()
    if payment:
        refund_payment(payment.id)