from django.contrib import admin
from .models import Experience


@admin.register(Experience)
class ExperienceAdmin(admin.ModelAdmin):
    list_display = ("title", "is_active")
    list_filter = ("is_active",)
    search_fields = ("title", "description")
    filter_horizontal = ("movies", "events")

    fields = (
        "title",
        "description",
        "poster",
        "movies",
        "events",
        "is_active",
    )