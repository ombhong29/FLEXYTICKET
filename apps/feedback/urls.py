from django.urls import path
from . import views

urlpatterns = [
    path("", views.submit_feedback, name="submit-feedback"),

    path(
        "my-feedback/",
        views.my_feedback,
        name="my-feedback"
    ),
    path(
    "movie/<int:movie_id>/review/",
    views.submit_movie_review,
    name="submit-movie-review"
    ),
    path(
    "event/<int:event_id>/review/",
    views.submit_event_review,
    name="submit-event-review"
    ),
]