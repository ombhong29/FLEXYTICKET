from django.shortcuts import render, get_object_or_404
from django.db.models import Q, Avg, Count
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny

from apps.feedback.models import Feedback

from apps.accounts.permissions import IsOrganizer

from django.utils import timezone
from apps.shows.models import Show
from .models import Category, Event
from .permissions import IsApprovedOrganizerOrReadOnly
from .serializers import CategorySerializer, EventSerializer


class CategoryViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Category.objects.all()
    serializer_class = CategorySerializer
    permission_classes = [AllowAny]


class EventViewSet(viewsets.ModelViewSet):
    serializer_class = EventSerializer
    permission_classes = [IsApprovedOrganizerOrReadOnly]
    filterset_fields = ["city", "category"]
    search_fields = ["title", "description"]
    ordering_fields = ["created_at", "title"]

    def get_queryset(self):
        events = Event.objects.select_related("organizer", "category")  # fewer queries
        visible = Q(is_published=True)
        if self.request.user.is_authenticated:
            visible |= Q(organizer__user=self.request.user)  # plus your own drafts
        return events.filter(visible)

    def perform_create(self, serializer):
        serializer.save(organizer=self.request.user.organizer_profile)  # owner

    @action(detail=False, permission_classes=[IsOrganizer])  # /api/events/mine/
    def mine(self, request):
        events = self.filter_queryset(self.get_queryset().filter(organizer__user=request.user))
        page = self.paginate_queryset(events)
        return self.get_paginated_response(self.get_serializer(page, many=True).data)

def event_list(request):
        events = (
            Event.objects
            .filter(is_published=True)
            .select_related("category")
            .order_by("-created_at", "-id")
        )

        context = {
            "events": events,
        }

        return render(request, "events/list.html", context)

def event_detail(request, event_id):

    event = get_object_or_404(
        Event,
        id=event_id,
        is_published=True
    )

    # Upcoming showtimes
    upcoming_shows = Show.objects.filter(
        event=event,
        is_active=True,
        start_time__gte=timezone.now()
    ).select_related(
        "screen",
        "screen__venue"
    ).prefetch_related(
        "prices__category",
        "show_seats__seat__category",
    )

    # Build category-wise ticket availability for each event show.
    for show in upcoming_shows:
        show_seats = list(show.show_seats.all())

        category_availability = []

        for price in show.prices.filter(
            category__name__in=[
                "FanPit Left",
                "FanPit Right",
                "VVIP",
                "VIP",
            ]
        ):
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

    # Approved event reviews
    reviews = Feedback.objects.filter(
        event=event,
        feedback_type=Feedback.FeedbackType.EVENT,
        status=Feedback.Status.APPROVED
    ).select_related(
        "user"
    )

    # Rating summary
    rating_summary = reviews.filter(
        rating__gt=0
    ).aggregate(
        average_rating=Avg("rating"),
        total_ratings=Count("id")
    )

    # Similar events
    similar_events = Event.objects.filter(
        is_published=True
    ).exclude(
        id=event.id
    ).filter(
        Q(category=event.category) | Q(city=event.city)
    ).select_related(
        "category"
    ).order_by(
        "-created_at"
    )[:6]

    context = {
        "event": event,
        "upcoming_shows": upcoming_shows,
        "reviews": reviews,
        "average_rating": rating_summary["average_rating"],
        "total_ratings": rating_summary["total_ratings"],
        "similar_events": similar_events,
    }

    return render(request, "events/detail.html", context)

def event_ticket_selection(request, event_id, show_id):

    event = get_object_or_404(
        Event,
        id=event_id,
        is_published=True
    )

    show = get_object_or_404(
        Show.objects.select_related(
            "event",
            "screen",
            "screen__venue"
        ).prefetch_related(
            "prices__category",
            "show_seats__seat__category"
        ),
        id=show_id,
        event=event,
        is_active=True,
        start_time__gte=timezone.now()
    )

    # Read requested ticket quantity.
    try:
        requested_seats = int(request.GET.get("qty", 1))
    except (TypeError, ValueError):
        requested_seats = 1

    requested_seats = max(1, min(requested_seats, 10))

    context = {
        "event": event,
        "show": show,
        "show_id": show.id,
        "requested_seats": requested_seats,
    }

    return render(
        request,
        "events/tickets.html",
        context
    )
