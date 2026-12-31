import uuid

from django.conf import settings
from django.db import models
from django.db.models import Q


class Booking(models.Model):
    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        CONFIRMED = "CONFIRMED", "Confirmed"
        EXPIRED = "EXPIRED", "Expired"
        CANCELLED = "CANCELLED", "Cancelled"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="bookings")
    show = models.ForeignKey("shows.Show", on_delete=models.PROTECT, related_name="bookings")
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING, db_index=True)
    total_amount = models.DecimalField(max_digits=10, decimal_places=2)
    expires_at = models.DateTimeField()  # when the hold ends
    lock_token = models.UUIDField(default=uuid.uuid4, editable=False)  # proves the Redis locks are ours
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]

    def __str__(self):
        return f"Booking {self.id} ({self.status})"


class BookingSeat(models.Model):
    booking = models.ForeignKey(Booking, on_delete=models.CASCADE, related_name="booking_seats")
    show_seat = models.ForeignKey("shows.ShowSeat", on_delete=models.PROTECT, related_name="booking_seats")
    price = models.DecimalField(max_digits=8, decimal_places=2)  # price at booking time
    is_active = models.BooleanField(default=True)  # False once cancelled or expired

    class Meta:
        constraints = [
            # the database's own guard: one ACTIVE booking per seat per show
            models.UniqueConstraint(
                fields=["show_seat"], condition=Q(is_active=True), name="one_active_booking_per_seat"
            )
        ]

class RescheduleHistory(models.Model):
    booking = models.ForeignKey(
        Booking,
        on_delete=models.PROTECT,
        related_name="reschedule_history"
    )

    old_show = models.ForeignKey(
        "shows.Show",
        on_delete=models.PROTECT,
        related_name="old_reschedules"
    )

    new_show = models.ForeignKey(
        "shows.Show",
        on_delete=models.PROTECT,
        related_name="new_reschedules"
    )

    old_seats = models.JSONField(default=list)
    new_seats = models.JSONField(default=list)

    old_amount = models.DecimalField(
        max_digits=10,
        decimal_places=2
    )

    new_amount = models.DecimalField(
        max_digits=10,
        decimal_places=2
    )

    price_difference = models.DecimalField(
        max_digits=10,
        decimal_places=2
    )

    created_at = models.DateTimeField(auto_now_add=True)
    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        COMPLETED = "COMPLETED", "Completed"
        FAILED = "FAILED", "Failed"

    status = models.CharField(
        max_length=10,
        choices=Status.choices,
        default=Status.PENDING,
        db_index=True
        )
    lock_token = models.UUIDField(
    default=uuid.uuid4,
    editable=False
    )

    expires_at = models.DateTimeField(
    null=True,
    blank=True,
    db_index=True
    )
    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Reschedule for Booking {self.booking_id}"