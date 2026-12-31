
from decimal import Decimal, ROUND_HALF_UP

from django import forms
from django.contrib import admin

from .models import Movie


class MovieAdminForm(forms.ModelForm):
    duration_hours = forms.DecimalField(
        label="Duration (Hours)",
        max_digits=5,
        decimal_places=2,
        min_value=Decimal("0.01"),
        help_text="Example: 2.5 means 2 hours 30 minutes.",
    )

    class Meta:
        model = Movie
        exclude = ("duration_minutes",)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        if self.instance and self.instance.pk:
            self.initial["duration_hours"] = (
                Decimal(self.instance.duration_minutes) / Decimal("60")
            ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    def save(self, commit=True):
        movie = super().save(commit=False)

        hours = self.cleaned_data["duration_hours"]
        movie.duration_minutes = int(
            (hours * Decimal("60")).quantize(
                Decimal("1"),
                rounding=ROUND_HALF_UP,
            )
        )

        if commit:
            movie.save()
            self.save_m2m()

        return movie


@admin.register(Movie)
class MovieAdmin(admin.ModelAdmin):
    form = MovieAdminForm

    list_display = (
        "title",
        "language",
        "genre",
        "certification",
        "release_date",
        "is_now_showing",
        "is_active",
    )

    list_filter = (
        "language",
        "genre",
        "certification",
        "is_now_showing",
        "is_active",
    )

    search_fields = (
        "title",
        "description",
    )

    ordering = ("-release_date",)

    fieldsets = (
        ("Basic Information", {
            "fields": (
                "title",
                "description",
                "tagline",
                "poster",
            )
        }),

        ("Movie Details", {
            "fields": (
                "language",
                "genre",
                "duration_hours",
                "release_date",
                "certification",
                "formats",
            )
        }),

        ("Media", {
            "fields": (
                "trailer_url",
            )
        }),

        ("Availability", {
            "fields": (
                "is_now_showing",
                "is_active",
            )
        }),
    )
