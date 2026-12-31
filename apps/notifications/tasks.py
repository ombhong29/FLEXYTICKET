from celery import shared_task
from django.core.mail import send_mail
from django.utils import timezone

from apps.bookings.models import Booking
from apps.payments.models import Payment

from .models import Notification


def _notify(user, key, title, message):
    """Save the notification once, and send its email once."""
    notification, _ = Notification.objects.get_or_create(
        key=key, defaults={"user": user, "title": title, "message": message}
    )
    if notification.emailed_at:
        return "already sent"  # a retry or a repeat must not send a second email
    if user.email:
        send_mail(title, message, None, [user.email])
    notification.emailed_at = timezone.now()
    notification.save(update_fields=["emailed_at"])
    return "sent"


# autoretry_for: if sending fails (OSError covers network and SMTP errors), try again later.
# retry_backoff: wait 1s, 2s, 4s, 8s... between tries (never more than 5 minutes).
RETRY = dict(autoretry_for=(OSError,), retry_backoff=True, retry_backoff_max=300, max_retries=5)


@shared_task(**RETRY)
def send_booking_confirmation(booking_id):  # we pass an ID, never an object
    booking = Booking.objects.select_related("user", "show").get(pk=booking_id)
    seats = ", ".join(
        f"{bs.show_seat.seat.row}{bs.show_seat.seat.number}"
        for bs in booking.booking_seats.select_related("show_seat__seat")
    )
    message = (
        f"Hi {booking.user.username},\n\nYour booking #{booking.id} is confirmed.\n"
        f"Show: {booking.show}\nSeats: {seats}\nPaid: Rs {booking.total_amount}\n\nEnjoy the show!"
    )
    return _notify(booking.user, f"booking_confirmed:{booking.id}", "Your booking is confirmed", message)


@shared_task(**RETRY)
def send_refund_notice(payment_id):
    payment = Payment.objects.select_related("booking__user").get(pk=payment_id)
    message = (
        f"Hi {payment.booking.user.username},\n\nWe have refunded Rs {payment.amount} "
        f"for booking #{payment.booking_id}. It can take a few days to reach your account."
    )
    return _notify(payment.booking.user, f"refund:{payment.id}", "Your refund was issued", message)