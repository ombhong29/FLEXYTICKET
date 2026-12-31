from django.contrib import admin

from .models import Booking, BookingSeat


class BookingSeatInline(admin.TabularInline):
    model = BookingSeat
    extra = 0

    fields = (
        "show_seat",
        "price",
        "is_active",
    )

    readonly_fields = ("show_seat",)


@admin.register(Booking)
class BookingAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "show", "status", "total_amount", "expires_at")
    list_filter = ("status",)
    inlines = [BookingSeatInline]