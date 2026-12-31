from django.urls import path

from . import views

urlpatterns = [
    path(
        "organizer/",
        views.organizer_dashboard,
        name="organizer-dashboard",
    ),
]