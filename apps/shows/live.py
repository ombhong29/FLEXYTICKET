import logging
import redis

from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.db import transaction

from apps.bookings.redis_client import get_redis

from .models import ShowSeat


logger = logging.getLogger(__name__)


def broadcast_seats(show_id, show_seat_ids):
    seat_ids = list(show_seat_ids)

    if not seat_ids:
        return

    def send():
        seats = list(
            ShowSeat.objects.filter(
                show_id=show_id,
                id__in=seat_ids
            ).values("id", "status")
        )

        # Check Redis locks for these seats.
        redis_keys = [
            f"seatlock:{show_id}:{seat['id']}"
            for seat in seats
        ]

        try:
            redis_locks = (
                get_redis().mget(redis_keys)
                if redis_keys else []
            )

            for seat, lock_token in zip(seats, redis_locks):
                if seat["status"] == "AVAILABLE" and lock_token:
                    seat["status"] = "HELD"

        except redis.RedisError:
            logger.exception(
                "Could not read Redis locks while broadcasting seats."
            )

        channel_layer = get_channel_layer()

        async_to_sync(channel_layer.group_send)(
            f"show_{show_id}",
            {
                "type": "seat.update",
                "seats": seats
            }
        )

    transaction.on_commit(send, robust=True)