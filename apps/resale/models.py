from django.conf import settings
from django.db import models
from django.db.models import Q


class ResaleListing(models.Model):

    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Active"
        SOLD = "SOLD", "Sold"
        CANCELLED = "CANCELLED", "Cancelled"
        EXPIRED = "EXPIRED", "Expired"

    seller = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="resale_listings"
    )

    booking_seat = models.ForeignKey(
        "bookings.BookingSeat",
        on_delete=models.PROTECT,
        related_name="resale_listings"
    )

    resale_price = models.DecimalField(
        max_digits=8,
        decimal_places=2
    )

    status = models.CharField(
        max_length=10,
        choices=Status.choices,
        default=Status.ACTIVE,
        db_index=True
    )

    created_at = models.DateTimeField(auto_now_add=True)

    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.CheckConstraint(
                condition=Q(resale_price__gt=0),
                name="resale_price_positive"
            ),
            models.UniqueConstraint(
                fields=["booking_seat"],
                condition=Q(status="ACTIVE"),
                name="one_active_resale_per_ticket"
            ),
        ]

    def __str__(self):
        return f"Resale Listing {self.id} - {self.status}"



class ResalePurchase(models.Model):

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        COMPLETED = "COMPLETED", "Completed"
        FAILED = "FAILED", "Failed"

    listing = models.ForeignKey(
        ResaleListing,
        on_delete=models.PROTECT,
        related_name="purchases"
    )

    buyer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="resale_purchases"
    )

    amount = models.DecimalField(
        max_digits=8,
        decimal_places=2
    )

    status = models.CharField(
        max_length=10,
        choices=Status.choices,
        default=Status.PENDING,
        db_index=True
    )

    created_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"Resale Purchase {self.id} - {self.status}"


class ResalePayment(models.Model):

    class Status(models.TextChoices):
        CREATED = "CREATED", "Created"
        PAID = "PAID", "Paid"
        FAILED = "FAILED", "Failed"
        REFUND_PENDING = "REFUND_PENDING", "Refund Pending"
        REFUNDED = "REFUNDED", "Refunded"

    purchase = models.OneToOneField(
        ResalePurchase,
        on_delete=models.PROTECT,
        related_name="payment"
    )

    razorpay_order_id = models.CharField(
        max_length=64,
        unique=True
    )

    razorpay_payment_id = models.CharField(
        max_length=64,
        unique=True,
        null=True,
        blank=True
    )

    amount = models.DecimalField(
        max_digits=8,
        decimal_places=2
    )

    currency = models.CharField(max_length=3, default="INR")

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.CREATED,
        db_index=True
    )

    created_at = models.DateTimeField(auto_now_add=True)
    paid_at = models.DateTimeField(null=True, blank=True)

    @property
    def amount_paise(self):
        return int(self.amount * 100)

    def __str__(self):
        return f"Resale Payment {self.id} - {self.status}"

class ResaleRefund(models.Model):
    payment = models.ForeignKey(
        ResalePayment,
        on_delete=models.PROTECT,
        related_name="refunds"
    )

    razorpay_refund_id = models.CharField(
        max_length=64,
        unique=True
    )

    amount = models.DecimalField(
        max_digits=8,
        decimal_places=2
    )

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Resale Refund {self.id} - {self.amount}"
