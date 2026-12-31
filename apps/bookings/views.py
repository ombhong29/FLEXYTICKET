from django.conf import settings
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from .serializers import BookingCreateSerializer, BookingSerializer, RescheduleBookingSerializer
from .services import (
    BookingError,
    cancel_booking,
    create_booking,
    create_reschedule_request,
    complete_reschedule,
)
from django.http import HttpResponseForbidden
from django.utils import timezone
from django.shortcuts import render, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.db.models import Q, Prefetch
from .models import Booking, BookingSeat
from apps.resale.models import ResaleListing
import json
import uuid
import redis

from django.http import JsonResponse
from django.views.decorators.http import require_POST
from django.views.decorators.csrf import csrf_protect

from apps.shows.models import Show, ShowSeat
from .redis_client import get_redis
class BookingViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):

    serializer_class = BookingSerializer  # default permission: logged in
    permission_classes = [IsAuthenticated]

    def get_queryset(self):  # you only ever see your own bookings
        return Booking.objects.filter(user=self.request.user).prefetch_related(
            "booking_seats__show_seat__seat"
        )

    def create(self, request):
        data = BookingCreateSerializer(data=request.data)
        data.is_valid(raise_exception=True)

        show_id = data.validated_data["show"]
        seat_ids = data.validated_data["seat_ids"]

        # Check whether this user has a matching guest seat hold.
        guest_hold = request.session.get("flexi_guest_hold")
        guest_token = None
        matching_guest_hold = False

        if isinstance(guest_hold, dict):
            held_show_id = guest_hold.get("show_id")
            held_seat_ids = guest_hold.get("seat_ids")

            if (
                held_show_id == show_id
                and isinstance(held_seat_ids, list)
                and set(held_seat_ids) == set(seat_ids)
            ):
                guest_token = guest_hold.get("token")
                matching_guest_hold = bool(guest_token)

        try:
            booking = create_booking(
                request.user,
                show_id,
                seat_ids,
                guest_token=guest_token
            )

        except BookingError as error:
            return Response(
                {"detail": error.message},
                status=error.status
            )

        # Clear the guest hold only after booking creation succeeds.
        if matching_guest_hold:
            request.session.pop("flexi_guest_hold", None)
            request.session.modified = True

        return Response(
            BookingSerializer(booking).data,
            status=status.HTTP_201_CREATED
        )

    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        booking = self.get_object()

        try:
            booking = cancel_booking(booking.id, request.user)
        except BookingError as error:
            return Response(
                {"detail": error.message},
                status=error.status
            )

        return Response(BookingSerializer(booking).data)

    @action(detail=True, methods=["post"])
    def reschedule(self, request, pk=None):
        booking = self.get_object()

        serializer = RescheduleBookingSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            history = create_reschedule_request(
                request.user,
                booking.id,
                serializer.validated_data["new_show"],
                serializer.validated_data["seat_ids"],
            )

            complete_reschedule(history.id)
            booking.refresh_from_db()

        except BookingError as error:
            return Response(
                {"detail": error.message},
                status=error.status
            )

        return Response(
            BookingSerializer(booking).data,
            status=status.HTTP_200_OK
        )


@login_required
def reschedule_page(request, booking_id):
        booking = get_object_or_404(
            Booking.objects.select_related(
                "show",
                "show__movie",
                "show__event",
            ),
            id=booking_id,
            user=request.user,
        )

        from apps.shows.models import Show

        # Find alternative shows for the same movie or event.
        if booking.show.movie_id:
            new_shows = Show.objects.filter(
                movie_id=booking.show.movie_id,
                is_active=True,
                start_time__gt=timezone.now(),
            )
        else:
            new_shows = Show.objects.filter(
                event_id=booking.show.event_id,
                is_active=True,
                start_time__gt=timezone.now(),
            )

        new_shows = (
            new_shows
            .exclude(id=booking.show_id)
            .prefetch_related("prices")
            .order_by("start_time")
        )

        return render(
            request,
            "bookings/reschedule.html",
            {
                "booking": booking,
                "new_shows": new_shows,
            },
        )

@require_POST
@csrf_protect
def guest_hold(request):
    """
    Temporarily reserve selected seats for a guest using Redis.
    No Booking record is created at this stage.
    """

    try:
        data = json.loads(request.body)

        show_id = int(data.get("show_id"))
        seat_ids = data.get("seat_ids")

        if not isinstance(seat_ids, list):
            return JsonResponse(
                {"detail": "Invalid seat selection."},
                status=400
            )

        if not 1 <= len(seat_ids) <= 10:
            return JsonResponse(
                {"detail": "Choose between 1 and 10 seats."},
                status=400
            )

        if any(
            isinstance(seat_id, bool) or not isinstance(seat_id, int)
            for seat_id in seat_ids
        ):
            return JsonResponse(
                {"detail": "Invalid seat IDs."},
                status=400
            )

        if len(set(seat_ids)) != len(seat_ids):
            return JsonResponse(
                {"detail": "Duplicate seats are not allowed."},
                status=400
            )

    except (ValueError, TypeError, json.JSONDecodeError):
        return JsonResponse(
            {"detail": "Invalid request data."},
            status=400
        )

    try:
        show = Show.objects.get(
            pk=show_id,
            is_active=True,
            start_time__gt=timezone.now()
        )
    except Show.DoesNotExist:
        return JsonResponse(
            {"detail": "Show not found or no longer available."},
            status=404
        )

    seats = list(
        ShowSeat.objects
        .filter(show=show, id__in=seat_ids)
        .select_related("seat__category")
    )

    if len(seats) != len(seat_ids):
        return JsonResponse(
            {"detail": "Some seats do not belong to this show."},
            status=400
        )

    if any(
        seat.status != ShowSeat.Status.AVAILABLE
        for seat in seats
    ):
        return JsonResponse(
            {"detail": "One or more seats are no longer available."},
            status=409
        )

    prices = {
        price.category_id: price.price
        for price in show.prices.all()
    }

    if any(
        seat.seat.category_id not in prices
        for seat in seats
    ):
        return JsonResponse(
            {"detail": "Some seats have no configured price."},
            status=400
        )

    r = get_redis()

    token = str(uuid.uuid4())
    ttl = settings.BOOKING_HOLD_MINUTES * 60

    keys = [
        f"seatlock:{show.id}:{seat_id}"
        for seat_id in seat_ids
    ]

    acquired = []

    # Release any previous guest hold belonging to this session.
    previous_hold = request.session.get("flexi_guest_hold")

    try:
        if previous_hold:
            previous_token = previous_hold.get("token")
            previous_show_id = previous_hold.get("show_id")
            previous_seat_ids = previous_hold.get("seat_ids", [])

            if previous_token and previous_show_id and isinstance(
                previous_seat_ids, list
            ):
                release_script = """
                if redis.call('get', KEYS[1]) == ARGV[1] then
                    return redis.call('del', KEYS[1])
                else
                    return 0
                end
                """

                for old_seat_id in previous_seat_ids:
                    old_key = (
                        f"seatlock:{previous_show_id}:{old_seat_id}"
                    )

                    r.eval(
                        release_script,
                        1,
                        old_key,
                        str(previous_token)
                    )

        # Acquire all selected seat locks.
        for key in keys:
            result = r.set(
                key,
                token,
                nx=True,
                ex=ttl
            )

            if not result:
                raise ValueError(
                    "One or more seats were just taken. "
                    "Please choose again."
                )

            acquired.append(key)

    except ValueError as error:
        release_script = """
        if redis.call('get', KEYS[1]) == ARGV[1] then
            return redis.call('del', KEYS[1])
        else
            return 0
        end
        """

        for key in acquired:
            r.eval(release_script, 1, key, token)

        return JsonResponse(
            {"detail": str(error)},
            status=409
        )

    except redis.RedisError:
        return JsonResponse(
            {"detail": "Seat holding is temporarily unavailable."},
            status=503
        )

    # Store ownership information in the visitor's Django session.
    request.session["flexi_guest_hold"] = {
        "show_id": show.id,
        "seat_ids": seat_ids,
        "token": token,
    }

    request.session.modified = True

    return JsonResponse({
        "success": True,
        "message": "Seats temporarily held.",
        "expires_in": ttl,
    }, status=201)
@login_required
def reschedule_seats(request, booking_id, show_id):
    from apps.shows.models import Show

    booking = get_object_or_404(
        Booking.objects.prefetch_related(
            "booking_seats__show_seat__seat"
        ),
        id=booking_id,
        user=request.user,
        status=Booking.Status.CONFIRMED,
    )

    new_show = get_object_or_404(
        Show.objects.select_related("movie", "event", "screen"),
        id=show_id,
        is_active=True,
        start_time__gt=timezone.now(),
    )

    # Ensure the new show belongs to the same movie or event.
    if booking.show.movie_id:
        if new_show.movie_id != booking.show.movie_id:
            return HttpResponseForbidden("Invalid replacement showtime.")
    else:
        if new_show.event_id != booking.show.event_id:
            return HttpResponseForbidden("Invalid replacement showtime.")

    # Count seats in the original booking.
    required_seats = booking.booking_seats.filter(
        is_active=True
    ).count()

    return render(
        request,
        "bookings/reschedule_seats.html",
        {
            "booking": booking,
            "new_show": new_show,
            "required_seats": required_seats,
            "show_id": new_show.id,
        },
    )


@login_required
def my_bookings(request):

    search_query = request.GET.get("search", "").strip()

    bookings = (
        Booking.objects
        .filter(user=request.user)
        .select_related(
            "show",
            "show__movie",
            "show__event",
            "show__screen",
        )
        .prefetch_related(
            "booking_seats__show_seat__seat",
            Prefetch(
                "booking_seats__resale_listings",
                queryset=ResaleListing.objects.filter(
                    status=ResaleListing.Status.ACTIVE
                ),
                to_attr="active_resale_listings",
            ),
        )
        .order_by("-created_at")
    )

    if search_query:
        search_terms = [
            term.strip()
            for term in search_query.split(",")
            if term.strip()
        ]

        for term in search_terms:
            filters = (
                Q(show__movie__title__icontains=term)
                | Q(show__event__title__icontains=term)
                | Q(status__icontains=term)
            )

            if term.isdigit():
                filters |= Q(id=int(term))

            bookings = bookings.filter(filters)

    return render(
        request,
        "bookings/my_bookings.html",
        {
            "bookings": bookings,
            "search_query": search_query,
            "now": timezone.now(),
        },
    )