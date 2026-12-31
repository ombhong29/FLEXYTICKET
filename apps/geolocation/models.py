from django.db import models


class CityBoundary(models.Model):
    city_name = models.CharField(max_length=100, unique=True)

    # GeoJSON polygon representing the supported city's boundary.
    boundary_geojson = models.JSONField()

    is_active = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["city_name"]
        verbose_name = "City Boundary"
        verbose_name_plural = "City Boundaries"

    def __str__(self):
        return self.city_name