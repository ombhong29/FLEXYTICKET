
from django.contrib import admin

from .forms import CityBoundaryAdminForm
from .models import CityBoundary


@admin.register(CityBoundary)
class CityBoundaryAdmin(admin.ModelAdmin):

    form = CityBoundaryAdminForm
    fields = (
    "city_name",
    "boundary_geojson",
    "is_active",
    )
    change_form_template = (
        "admin/geolocation/cityboundary/change_form.html"
    )

    list_display = (
        "city_name",
        "is_active",
        "created_at",
    )

    list_filter = ("is_active",)

    search_fields = ("city_name",)

    ordering = ("city_name",)

    class Media:
        css = {
            "all": [
                "https://unpkg.com/leaflet@1.9.4/dist/leaflet.css",
                "https://cdnjs.cloudflare.com/ajax/libs/leaflet.draw/1.0.4/leaflet.draw.css",
                "geolocation/admin/geofence-map.css",
            ]
        }

        js = [
            "https://unpkg.com/leaflet@1.9.4/dist/leaflet.js",
            "https://cdnjs.cloudflare.com/ajax/libs/leaflet.draw/1.0.4/leaflet.draw.js",
            "geolocation/admin/geofence-map.js",
        ]
