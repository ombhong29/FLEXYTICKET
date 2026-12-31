from django.db import models
from django.db.models import Q


class Payment(models.Model):
    class Status(models.TextChoices):
        CREATED = "CREATED", "Created"            # order exists, money not received
        PAID = "PAID", "Paid"                      # verified by our server
        REFUND_PENDING = "REFUND_PENDING", "Refund pending"  # refund must be retried
        REFUNDED = "REFUNDED", "Refunded"

    booking = models.ForeignKey("bookings.Booking", on_delete=models.PROTECT, related_name="payments")
    reschedule = models.ForeignKey(
    "bookings.RescheduleHistory",
    on_delete=models.PROTECT,
    null=True,
    blank=True,
    related_name="payments"
    )
    razorpay_order_id = models.CharField(max_length=64, unique=True)
    razorpay_payment_id = models.CharField(max_length=64, unique=True, null=True, blank=True)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    currency = models.CharField(max_length=3, default="INR")
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.CREATED, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    paid_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at", "-id"]

        constraints = [
            # Only one successful original booking payment.
            models.UniqueConstraint(
                fields=["booking"],
                condition=Q(
                    reschedule__isnull=True,
                    status__in=["PAID", "REFUND_PENDING", "REFUNDED"],
                ),
                name="one_paid_original_payment_per_booking",
            ),

            # Only one successful payment per reschedule.
            models.UniqueConstraint(
                fields=["reschedule"],
                condition=Q(
                    reschedule__isnull=False,
                    status__in=["PAID", "REFUND_PENDING", "REFUNDED"],
                ),
                name="one_paid_payment_per_reschedule",
            ),
        ]

    @property
    def amount_paise(self):
        return int(self.amount * 100)  # Razorpay uses the smallest unit: paise

    def __str__(self):
        return f"{self.razorpay_order_id} ({self.status})"


class Refund(models.Model):
    payment = models.ForeignKey(Payment, on_delete=models.PROTECT, related_name="refunds")
    razorpay_refund_id = models.CharField(max_length=64, unique=True)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    created_at = models.DateTimeField(auto_now_add=True)


class WebhookEvent(models.Model):
    """One row per webhook we have handled. The unique id makes repeats harmless."""
    event_id = models.CharField(max_length=100, unique=True)
    event_type = models.CharField(max_length=50)
    received_at = models.DateTimeField(auto_now_add=True)