from django.contrib import admin
from .models import Feedback


@admin.register(Feedback)
class FeedbackAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "user",
        "feedback_type",
        "rating",
        "status",
        "created_at",
    )

    list_filter = (
        "feedback_type",
        "status",
        "rating",
        "created_at",
    )

    search_fields = (
        "user__username",
        "comment",
    )

    readonly_fields = (
        "created_at",
        "updated_at",
    )

    ordering = ("-created_at",)