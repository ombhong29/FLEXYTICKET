
from django.contrib import admin

from .models import Show, ShowPrice, ShowSeat
from .services import generate_show_seats

from io import StringIO

from django.core.management import call_command
from django.shortcuts import render
from django.urls import path

class ShowPriceInline(admin.TabularInline):
    model = ShowPrice
    extra = 0



@admin.register(Show)
class ShowAdmin(admin.ModelAdmin):
    change_list_template = "admin/shows/show/change_list.html"
    list_display = (
        "id",
        "get_title",
        "screen",
        "format",
        "start_time",
        "end_time",
        "is_active",
    )

    list_filter = (
        "is_active",
        "format",
        "screen",
        "start_time",
    )

    search_fields = (
        "movie__title",
        "event__title",
        "screen__name",
    )

    ordering = ("start_time",)

    date_hierarchy = "start_time"

    list_per_page = 25

    inlines = [ShowPriceInline]

    def get_urls(self):
        urls = super().get_urls()

        custom_urls = [
            path(
                "schedule-generator/",
                self.admin_site.admin_view(
                    self.schedule_generator_view
                ),
                name="shows_show_schedule_generator",
            ),
        ]

        return custom_urls + urls

    def schedule_generator_view(self, request):
        output = StringIO()

        call_command(
            "generate_schedule",
            stdout=output,
            no_color=True,
        )

        context = {
            **self.admin_site.each_context(request),
            "opts": self.model._meta,
            "title": "Schedule Generator",
            "schedule_output": output.getvalue(),
        }

        return render(
            request,
            "admin/shows/show/schedule_generator.html",
            context,
        )

    @admin.display(description="Movie / Event")
    def get_title(self, obj):
        return obj.movie or obj.event

    def save_related(self, request, form, formsets, change):
        super().save_related(request, form, formsets, change)

        # Generate any missing seat inventory without replacing existing seats.
        generate_show_seats(form.instance)


@admin.register(ShowPrice)
class ShowPriceAdmin(admin.ModelAdmin):

    list_display = (
        "id",
        "show",
        "category",
        "price",
    )

    list_filter = (
        "category",
        "show__screen",
    )

    search_fields = (
        "show__movie__title",
        "show__event__title",
        "category__name",
    )

    list_select_related = (
        "show",
        "category",
        "show__movie",
        "show__event",
    )

    list_per_page = 25


@admin.register(ShowSeat)
class ShowSeatAdmin(admin.ModelAdmin):

    list_display = (
        "id",
        "show",
        "seat",
        "status",
    )

    list_filter = (
        "status",
        "show__screen",
        "show__start_time",
    )

    search_fields = (
        "show__movie__title",
        "show__event__title",
        "seat__row",
        "seat__number",
    )

    list_select_related = (
        "show",
        "seat",
        "show__movie",
        "show__event",
    )

    list_editable = ("status",)

    list_per_page = 50
