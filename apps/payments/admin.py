from django.contrib import admin

from .models import Payment, Refund, WebhookEvent
from .services import refund_payment


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ("razorpay_order_id", "booking", "amount", "status", "paid_at")
    list_filter = ("status",)
    actions = ["retry_refund"]

    @admin.action(description="Retry refund for selected payments")
    def retry_refund(self, request, queryset):
        for payment in queryset.filter(status__in=["PAID", "REFUND_PENDING"]):
            refund_payment(payment.id)


admin.site.register(Refund)
admin.site.register(WebhookEvent)