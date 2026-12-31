from django.contrib import admin
from .models import ResaleListing


@admin.register(ResaleListing)
class ResaleListingAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "seller",
        "booking_seat",
        "resale_price",
        "status",
        "created_at",
    )

    list_filter = ("status", "created_at")

    search_fields = (
        "seller__username",
        "seller__email",
    )

    readonly_fields = ("created_at", "updated_at")