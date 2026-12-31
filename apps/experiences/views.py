
from django.shortcuts import render
from django.db.models import Prefetch

from apps.events.models import Event
from apps.movies.models import Movie
from .models import Experience


def discover(request):
    # Active experiences
    experiences = Experience.objects.filter(
        is_active=True
    ).prefetch_related(
        Prefetch(
            "movies",
            queryset=Movie.objects.filter(is_active=True)
        ),
        Prefetch(
            "events",
            queryset=Event.objects.filter(is_published=True)
        ),
    )

    # Published events
    events = Event.objects.filter(
        is_published=True
    ).order_by("-id")

    # Selected filters
    selected_genre = request.GET.get("genre", "").strip()
    selected_language = request.GET.get("language", "").strip()
    selected_format = request.GET.get("format", "").strip()

    # Active movies
    movies = Movie.objects.filter(is_active=True)

    if selected_genre:
        movies = movies.filter(genre=selected_genre)

    if selected_language:
        movies = movies.filter(language=selected_language)

    if selected_format in ["2D", "3D", "IMAX", "4DX"]:
        movies = movies.filter(
            shows__format=selected_format,
            shows__is_active=True
        ).distinct()

    movies = movies.order_by("-release_date", "title")[:8]

    # Available genres
    genres = Movie.objects.filter(
        is_active=True
    ).exclude(
        genre=""
    ).values_list(
        "genre", flat=True
    ).distinct().order_by("genre")

    # Available languages
    languages = Movie.objects.filter(
        is_active=True
    ).exclude(
        language=""
    ).values_list(
        "language", flat=True
    ).distinct().order_by("language")

    # Available screening formats
    formats = ["2D", "3D", "IMAX", "4DX"]

    return render(
        request,
        "discover.html",
        {
            "experiences": experiences,
            "events": events,
            "movies": movies,
            "genres": genres,
            "languages": languages,
            "formats": formats,
            "selected_genre": selected_genre,
            "selected_language": selected_language,
            "selected_format": selected_format,
        }
    )