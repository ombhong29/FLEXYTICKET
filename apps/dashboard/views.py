from django.shortcuts import render, redirect
from django.utils import timezone

from apps.movies.models import Movie
from apps.events.models import Event
from apps.shows.models import Show
from apps.experiences.models import Experience
from django.contrib.auth.decorators import login_required
from django.contrib import messages

from apps.accounts.models import User

def home(request):
    print("CURRENT SELECTED CITY:", request.session.get("selected_city"))

    # Get active movies
    movies = Movie.objects.filter(
        is_active=True
    )[:8]

    # Get published events
    events = Event.objects.filter(
        is_published=True
    ).select_related("category")[:8]

    # Get upcoming active shows
    upcoming_shows = Show.objects.filter(
        is_active=True,
        start_time__gte=timezone.now()
    ).select_related(
        "movie",
        "event",
        "screen"
    )[:8]

    # Get active experiences
    experiences = Experience.objects.filter(
        is_active=True
    )[:6]

    context = {
        "movies": movies,
        "events": events,
        "upcoming_shows": upcoming_shows,
        "experiences": experiences,
    }

    return render(request, "home/index.html", context)

@login_required
def organizer_dashboard(request):

    # Only organizers can access this dashboard
    if request.user.role != User.Role.ORGANIZER:
        messages.error(request, "You do not have organizer access.")
        return redirect("home")

    # Organizer must be approved
    profile = getattr(request.user, "organizer_profile", None)

    if not profile or not profile.is_approved:
        messages.warning(
            request,
            "Your organizer account is awaiting approval."
        )
        return redirect("home")

    return render(
        request,
        "organizer/dashboard.html",
        {"profile": profile},
    )
def set_city(request):
    if request.method == "GET":
        city = request.GET.get("city", "").strip()

        if city:
            request.session["selected_city"] = city
            request.session.modified = True
            print("CITY SAVED:", request.session.get("selected_city"))
    return redirect("/")