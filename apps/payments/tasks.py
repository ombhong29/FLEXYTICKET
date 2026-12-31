from celery import shared_task

from .models import Payment
from .services import refund_payment


@shared_task
def retry_pending_refunds():
    """Runs every 5 minutes. Tries again for refunds that failed earlier."""
    ids = list(Payment.objects.filter(status=Payment.Status.REFUND_PENDING).values_list("id", flat=True))
    for payment_id in ids:
        refund_payment(payment_id)
    return len(ids)