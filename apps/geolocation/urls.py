from django.urls import path

from . import views


app_name = "geolocation"

urlpatterns = [
    path("detect-city/", views.detect_city, name="detect-city"),

    path(
    "reverse-geocode/",
    views.reverse_geocode,
    name="reverse-geocode",
    ),
]