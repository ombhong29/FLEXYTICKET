
from django.shortcuts import render, get_object_or_404
from django.utils import timezone

from django.db.models import Avg, Count, Q
from apps.feedback.models import Feedback

from datetime import date, timedelta
from django.utils.dateparse import parse_date
from django.utils.timezone import localdate

from rest_framework import viewsets
from rest_framework.permissions import SAFE_METHODS, AllowAny, IsAdminUser

from .models import Movie
from .serializers import MovieSerializer
from apps.shows.models import Show


class MovieViewSet(viewsets.ModelViewSet):
    serializer_class = MovieSerializer
    filterset_fields = ["language", "genre"]
    search_fields = ["title", "description"]
    ordering_fields = ["release_date", "title"]

    def get_permissions(self):
        if self.request.method in SAFE_METHODS:
            return [AllowAny()]
        return [IsAdminUser()]

    def get_queryset(self):
        if self.request.user.is_staff:
            return Movie.objects.all()

        return Movie.objects.filter(is_active=True)


def movie_detail(request, movie_id):

    movie = get_object_or_404(
        Movie,
        id=movie_id,
        is_active=True
    )

    # Upcoming showtimes
    upcoming_shows = Show.objects.filter(
        movie=movie,
        is_active=True,
        start_time__gte=timezone.now()
    ).select_related(
        "screen",
        "screen__venue"
    ).prefetch_related(
        "prices__category"
    )

    # Approved movie reviews
    reviews = Feedback.objects.filter(
        movie=movie,
        feedback_type=Feedback.FeedbackType.MOVIE,
        status=Feedback.Status.APPROVED
    ).select_related(
        "user"
    )

    # Rating summary (ignore reviews marked 0 - Not rated)
    rating_summary = reviews.filter(
        rating__gt=0
    ).aggregate(
        average_rating=Avg("rating"),
        total_ratings=Count("id")
    )

    # Similar movies
    similar_movies = Movie.objects.filter(
        is_active=True
    ).exclude(
        id=movie.id
    ).filter(
        Q(genre=movie.genre) | Q(language=movie.language)
    ).order_by(
        "-release_date"
    )[:6]

    context = {
        "movie": movie,
        "upcoming_shows": upcoming_shows,
        "reviews": reviews,
        "average_rating": rating_summary["average_rating"],
        "total_ratings": rating_summary["total_ratings"],
        "similar_movies": similar_movies,
    }

    return render(request, "movies/detail.html", context)

def movie_list(request):
    movies = Movie.objects.filter(
        is_active=True
    ).order_by("-release_date", "title")

    context = {
        "movies": movies,
    }

    return render(request, "movies/list.html", context)

def movie_showtimes(request, movie_id):
    movie = get_object_or_404(
        Movie,
        id=movie_id,
        is_active=True,
    )

    today = localdate()

    # Seven dates, beginning today.
    date_options = [
        today + timedelta(days=offset)
        for offset in range(7)
    ]

    # Read the selected date from the URL.
    selected_date = parse_date(
        request.GET.get("date", "")
    )

    # Only allow dates in our seven-day selector.
    if selected_date not in date_options:
        selected_date = today

    # Get shows for this movie and selected date.
    shows = Show.objects.filter(
        movie=movie,
        is_active=True,
        start_time__date=selected_date,
        start_time__gte=timezone.now(),
    ).select_related(
        "screen",
        "screen__venue",
    ).prefetch_related(
        "prices__category",
        "show_seats__seat__category",
    ).order_by(
        "screen__venue__name",
        "start_time",
    )

    # Respect the city selected in the FlexiTicket navbar.
    selected_city = request.session.get("selected_city")

    if selected_city:
        shows = shows.filter(
            screen__venue__city__iexact=selected_city
        )

    # Build category-wise availability for each show.
    for show in shows:
        show_seats = list(show.show_seats.all())

        category_availability = []

        for price in show.prices.all():
            category = price.category

            category_seats = [
                show_seat
                for show_seat in show_seats
                if show_seat.seat.category_id == category.id
            ]

            total_seats = len(category_seats)

            available_seats = sum(
                1 for seat in category_seats
                if seat.status == "AVAILABLE"
            )

            if total_seats == 0 or available_seats == 0:
                availability_status = "SOLD OUT"
            elif available_seats / total_seats <= 0.20:
                availability_status = "FILLING FAST"
            else:
                availability_status = "AVAILABLE"

            category_availability.append({
                "name": category.name,
                "price": price.price,
                "total": total_seats,
                "available": available_seats,
                "status": availability_status,
            })

        show.category_availability = category_availability

        total_available = sum(
            item["available"] for item in category_availability
        )

        if not category_availability or total_available == 0:
            show.overall_availability = "SOLD OUT"
        elif any(
            item["status"] == "FILLING FAST"
            for item in category_availability
        ):
            show.overall_availability = "FILLING FAST"
        else:
            show.overall_availability = "AVAILABLE"

    context = {
        "movie": movie,
        "shows": shows,
        "date_options": date_options,
        "selected_date": selected_date,
        "selected_city": selected_city,
    }

    return render(
        request,
        "movies/showtimes.html",
        context,
    )
