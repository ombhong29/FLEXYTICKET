from celery import shared_task

from .services import expire_stale_bookings


@shared_task
def expire_unpaid_bookings():
    """Runs every minute (see CELERY_BEAT_SCHEDULE). Frees seats of unpaid, timed-out bookings."""
    return expire_stale_bookings()