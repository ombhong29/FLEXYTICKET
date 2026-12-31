from django.db.models import Q
from django.shortcuts import render
from rest_framework import mixins, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from apps.bookings.redis_client import get_redis
from apps.events.permissions import IsApprovedOrganizerOrReadOnly

from .models import Show
from .serializers import ShowSerializer


class ShowViewSet(
    mixins.CreateModelMixin, mixins.ListModelMixin,
    mixins.RetrieveModelMixin, viewsets.GenericViewSet,
):
    serializer_class = ShowSerializer
    filterset_fields = ["movie", "event"]  # ?event=1 gives all its showtimes

    def get_permissions(self):
        if self.request.method == "POST":
            return [IsApprovedOrganizerOrReadOnly()]
        return [AllowAny()]

    def get_queryset(self):
        visible = Q(movie__is_active=True) | Q(event__is_published=True)
        if self.request.user.is_authenticated:
            visible |= Q(event__organizer__user=self.request.user)
        return Show.objects.filter(visible, is_active=True).prefetch_related("prices")

   
    @action(detail=True)  # /api/shows/1/seats/
    def seats(self, request, pk=None):
        show = self.get_object()

        prices = {
            p.category_id: p.price
            for p in show.prices.all()
        }

        show_seats = show.show_seats.select_related(
            "seat__category"
        )

        # Events use only the four ground-ticket categories.
        if show.event_id:
            event_categories = [
                "FanPit Left",
                "FanPit Right",
                "VVIP",
                "VIP",
            ]

            show_seats = show_seats.filter(
                seat__category__name__in=event_categories
            )

        show_seats = list(
            show_seats.order_by(
                "seat__row",
                "seat__number",
            )
        )

        # Only include seats that have a configured price.
        show_seats = [
            item for item in show_seats
            if item.seat.category_id in prices
        ]

        # Check Redis locks for all seats in one request.
        redis_keys = [
            f"seatlock:{show.id}:{item.id}"
            for item in show_seats
        ]

        redis_locks = get_redis().mget(redis_keys) if redis_keys else []

        # Identify the guest hold belonging to this browser session.
        guest_hold = request.session.get("flexi_guest_hold")

        own_guest_token = None
        own_guest_seat_ids = set()

        if isinstance(guest_hold, dict):
            if guest_hold.get("show_id") == show.id:
                token = guest_hold.get("token")
                seat_ids = guest_hold.get("seat_ids")

                if isinstance(token, str) and isinstance(seat_ids, list):
                    own_guest_token = token
                    own_guest_seat_ids = set(seat_ids)

        response_data = []

        for item, lock_token in zip(show_seats, redis_locks):

            seat_status = item.status

            # A Redis lock means an otherwise available seat is held.
            if seat_status == "AVAILABLE" and lock_token:
                seat_status = "HELD"

            held_by_current_session = (
                bool(own_guest_token)
                and item.id in own_guest_seat_ids
                and lock_token == own_guest_token
            )

            response_data.append({
                "id": item.id,
                "row": item.seat.row,
                "number": item.seat.number,
                "category": item.seat.category.name,
                "price": str(prices[item.seat.category_id]),
                "status": seat_status,
                "held_by_current_session": held_by_current_session,
            })

        return Response(response_data)

def seat_layout(request, show_id):
    from django.shortcuts import get_object_or_404

    show = get_object_or_404(
        Show.objects.select_related(
            "movie",
            "event",
            "screen__venue",
        ),
        id=show_id,
        is_active=True,
    )

    # Read the quantity selected in the showtime popup.
    try:
        requested_seats = int(request.GET.get("seats", 2))
    except (TypeError, ValueError):
        requested_seats = 2

    # Keep the requested quantity within the existing maximum.
    requested_seats = max(1, min(requested_seats, 10))

    return render(
        request,
        "seats.html",
        {
            "show_id": show.id,
            "show": show,
            "requested_seats": requested_seats,
        },
    )
