import uuid

from datetime import timedelta
from apps.shows.live import broadcast_seats
import redis
from django.conf import settings
from django.db import IntegrityError, transaction
from django.utils import timezone
from apps.shows.models import Show, ShowSeat

from .models import Booking, BookingSeat, RescheduleHistory
from .redis_client import get_redis

MAX_SEATS = 10
CANCEL_BEFORE_HOURS = 2

# delete the key only if it still holds OUR token (runs atomically inside Redis)
RELEASE_SCRIPT = """
if redis.call('get', KEYS[1]) == ARGV[1] then return redis.call('del', KEYS[1]) else return 0 end
"""
ADOPT_GUEST_LOCKS_SCRIPT = """
-- First verify that every seat lock belongs to this guest.
for i = 1, #KEYS do
    if redis.call('GET', KEYS[i]) ~= ARGV[1] then
        return 0
    end
end

-- Only after every lock is verified, renew all their expirations.
for i = 1, #KEYS do
    redis.call('EXPIRE', KEYS[i], tonumber(ARGV[2]))
end

return 1
"""


class BookingError(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.message, self.status = message, status


def _key(show_id, show_seat_id):
    return f"seatlock:{show_id}:{show_seat_id}"


def _release_keys(keys, token):
    try:
        r = get_redis()

        for key in keys:
            print("\n========== REDIS LOCK RELEASE ==========")
            print("KEY:", key)
            print("TOKEN:", token)
            print("BEFORE RELEASE:", r.get(key))

            result = r.eval(
                RELEASE_SCRIPT,
                1,
                key,
                str(token)
            )

            print("RELEASE RESULT:", result)
            print("AFTER RELEASE:", r.get(key))
            print("========================================\n")

    except redis.RedisError as exc:
        print("REDIS RELEASE ERROR:", repr(exc))
        raise



def release_locks(booking):
    keys = [_key(booking.show_id, bs.show_seat_id) for bs in booking.booking_seats.all()]
    _release_keys(keys, booking.lock_token)

def _acquire_reschedule_locks(show_id, seat_ids, token, ttl):
    """Acquire temporary Redis locks for replacement seats."""

    r = get_redis()
    keys = [_key(show_id, seat_id) for seat_id in seat_ids]
    acquired = []

    try:
        for key in keys:
            if not r.set(key, str(token), nx=True, ex=ttl):
                _release_keys(acquired, token)

                raise BookingError(
                    "One or more replacement seats were just taken. "
                    "Please choose again.",
                    409
                )

            acquired.append(key)

    except redis.RedisError:
        _release_keys(acquired, token)

        raise BookingError(
            "Seat holding is temporarily unavailable. Try again shortly.",
            503
        )

    return keys

def _free_seats(booking, new_status):
    """Make the booking inactive and return its seats to AVAILABLE."""

    # Get seat IDs before changing their active status.
    seat_ids = list(
        booking.booking_seats.values_list(
            "show_seat_id",
            flat=True
        )
    )

    booking.booking_seats.update(is_active=False)

    ShowSeat.objects.filter(
        id__in=seat_ids
    ).update(
        status=ShowSeat.Status.AVAILABLE
    )

    # Send live update only after the database transaction commits.
    broadcast_seats(booking.show_id, seat_ids)

    booking.status = new_status
    booking.save(update_fields=["status"])



def create_booking(user, show_id, seat_ids, guest_token=None):
    print("\n========== CREATE BOOKING STARTED ==========")

    expire_stale_bookings()

    seat_ids = list(dict.fromkeys(seat_ids))

    if not 1 <= len(seat_ids) <= MAX_SEATS:
        raise BookingError(f"Choose between 1 and {MAX_SEATS} seats.")

    try:
        show = Show.objects.get(pk=show_id, is_active=True)
    except Show.DoesNotExist:
        raise BookingError("Show not found.", 404)

    if show.start_time <= timezone.now():
        raise BookingError("This show has already started.")

    booking = Booking(user=user, show=show)

    ttl = settings.BOOKING_HOLD_MINUTES * 60
    keys = [_key(show.id, i) for i in seat_ids]

    acquired = []

    # LAYER 1: REDIS LOCK CREATION OR GUEST LOCK ADOPTION
    try:
        r = get_redis()

        print("REDIS CONNECTION:", r)
        print(
            "REDIS DATABASE:",
            r.connection_pool.connection_kwargs.get("db")
        )
        print("REDIS PING:", r.ping())
        print("EXPECTED TTL:", ttl)

        if guest_token:
            # A guest already holds these seats.
            # Adopt those locks instead of creating new ones.
            print("GUEST LOCK ADOPTION STARTED")

            try:
                guest_token = str(uuid.UUID(str(guest_token)))
            except (ValueError, TypeError, AttributeError):
                raise BookingError(
                    "Guest seat hold is invalid. Please select your seats again.",
                    409
                )

            booking.lock_token = uuid.UUID(guest_token)

            result = r.eval(
                ADOPT_GUEST_LOCKS_SCRIPT,
                len(keys),
                *keys,
                guest_token,
                ttl
            )

            if result != 1:
                raise BookingError(
                    "Your seat hold has expired or the seats are no longer available. Please select again.",
                    409
                )

            print("GUEST LOCKS SUCCESSFULLY ADOPTED")

        else:
            # Normal logged-in booking: create new Redis locks.
            for key in keys:
                print("\nATTEMPTING LOCK:", key)

                result = r.set(
                    key,
                    str(booking.lock_token),
                    nx=True,
                    ex=ttl
                )

                print("REDIS SET RESULT:", result)

                if not result:
                    print("LOCK ALREADY EXISTS:", key)

                    _release_keys(acquired, booking.lock_token)

                    raise BookingError(
                        "One or more seats were just taken. Please choose again.",
                        409
                    )

                acquired.append(key)

                print("LOCK CREATED:", key)
                print("LOCK VALUE:", r.get(key))
                print("LOCK TTL:", r.ttl(key))

    except BookingError:
        raise

    except redis.RedisError as exc:
        print("REDIS LOCK CREATION ERROR:", repr(exc))

        _release_keys(acquired, booking.lock_token)

        raise BookingError(
            "Seat holding is temporarily unavailable. Try again shortly.",
            503
        )

    # LAYER 2: DATABASE TRANSACTION
    try:
        with transaction.atomic():

            print("\nDATABASE TRANSACTION STARTED")

            seats = list(
                ShowSeat.objects.select_for_update()
                .filter(
                    show=show,
                    id__in=seat_ids
                )
                .select_related("seat")
                .order_by("id")
            )

            if len(seats) != len(seat_ids):
                raise BookingError(
                    "Some seats do not belong to this show."
                )

            if any(
                s.status != ShowSeat.Status.AVAILABLE
                for s in seats
            ):
                raise BookingError(
                    "One or more seats are no longer available.",
                    409
                )

            prices = {
                p.category_id: p.price
                for p in show.prices.all()
            }

            if any(
                s.seat.category_id not in prices
                for s in seats
            ):
                raise BookingError("Some seats have no price.")

            booking.total_amount = sum(
                prices[s.seat.category_id]
                for s in seats
            )

            booking.expires_at = (
                timezone.now() + timedelta(seconds=ttl)
            )

            booking.save()

            BookingSeat.objects.bulk_create([
                BookingSeat(
                    booking=booking,
                    show_seat=s,
                    price=prices[s.seat.category_id]
                )
                for s in seats
            ])

            ShowSeat.objects.filter(
                id__in=seat_ids
            ).update(
                status=ShowSeat.Status.HELD
            )

            print("DATABASE SEATS UPDATED TO HELD")

            # Broadcast only after successful database commit.
            broadcast_seats(show.id, seat_ids)

            print("BROADCAST CALLBACK REGISTERED")

    except IntegrityError:
        print("DATABASE INTEGRITY ERROR")

        _release_keys(keys, booking.lock_token)

        raise BookingError(
            "One or more seats are no longer available.",
            409
        )

    except Exception as exc:
        print("BOOKING TRANSACTION FAILED:", repr(exc))

        _release_keys(keys, booking.lock_token)

        raise

    print("\n========== BOOKING COMPLETED ==========")
    print("BOOKING ID:", booking.id)
    print("BOOKING STATUS:", booking.status)
    print("REDIS LOCKS:", keys)

    return booking


def confirm_booking(booking_id):
    """Confirm a booking after payment verification."""

    with transaction.atomic():
        booking = (
            Booking.objects
            .select_for_update()
            .get(pk=booking_id)
        )

        if booking.status not in (
            Booking.Status.PENDING,
            Booking.Status.CONFIRMED,
        ):
            raise BookingError(
                "This booking can no longer be confirmed.",
                409
            )

        if (
            booking.status == Booking.Status.PENDING
            and booking.expires_at <= timezone.now()
        ):
            raise BookingError(
                "This booking has expired.",
                409
            )

        seat_ids = list(
            booking.booking_seats.filter(
                is_active=True
            ).values_list("show_seat_id", flat=True)
        )

        if not seat_ids:
            raise BookingError(
                "No active seats found for this booking.",
                409
            )

        # Lock and retrieve only seats belonging to this booking's show.
        seats = list(
            ShowSeat.objects
            .select_for_update()
            .filter(
                show_id=booking.show_id,
                id__in=seat_ids
            )
            .order_by("id")
        )

        if len(seats) != len(seat_ids):
            raise BookingError(
                "One or more booking seats are invalid.",
                409
            )

        # Pending bookings must still hold every selected seat.
        if booking.status == Booking.Status.PENDING:
            if any(
                seat.status != ShowSeat.Status.HELD
                for seat in seats
            ):
                raise BookingError(
                    "One or more seats are no longer held.",
                    409
                )

        # An already-confirmed booking must not overwrite
        # seats that have since become unavailable.
        else:
            if any(
                seat.status not in (
                    ShowSeat.Status.HELD,
                    ShowSeat.Status.BOOKED,
                )
                for seat in seats
            ):
                raise BookingError(
                    "One or more confirmed seats are no longer available.",
                    409
                )

        ShowSeat.objects.filter(
            show_id=booking.show_id,
            id__in=seat_ids
        ).update(
            status=ShowSeat.Status.BOOKED
        )

        if booking.status != Booking.Status.CONFIRMED:
            booking.status = Booking.Status.CONFIRMED
            booking.save(update_fields=["status"])

        broadcast_seats(booking.show_id, seat_ids)

        # Release Redis locks only after the outermost DB transaction commits.
        transaction.on_commit(
            lambda: release_locks(booking)
        )

    return booking

def cancel_booking(booking_id, user):
    with transaction.atomic():
        booking = Booking.objects.select_for_update().get(
            pk=booking_id,
            user=user
        )

        if booking.status not in (
            Booking.Status.PENDING,
            Booking.Status.CONFIRMED
        ):
            raise BookingError(
                "This booking cannot be cancelled.",
                409
            )

        if booking.status == Booking.Status.CONFIRMED and (
            booking.show.start_time - timezone.now()
            < timedelta(hours=CANCEL_BEFORE_HOURS)
        ):
            raise BookingError(
                f"Confirmed bookings can be cancelled until "
                f"{CANCEL_BEFORE_HOURS} hours before the show."
            )

        # Deactivate existing resale listings.
        from apps.resale.models import ResaleListing

        ResaleListing.objects.filter(
            booking_seat__booking=booking,
            status=ResaleListing.Status.ACTIVE
        ).update(
            status=ResaleListing.Status.CANCELLED
        )

        # Release booking seats.
        _free_seats(
            booking,
            Booking.Status.CANCELLED
        )

    release_locks(booking)

    return booking


def expire_stale_bookings():
    """Release seats of unpaid bookings whose hold time ran out. Returns how many."""
    ids = list(Booking.objects.filter(status=Booking.Status.PENDING, expires_at__lte=timezone.now())
               .values_list("id", flat=True))
    count = 0
    for booking_id in ids:
        with transaction.atomic():
            booking = Booking.objects.select_for_update().get(pk=booking_id)
            if booking.status != Booking.Status.PENDING:
                continue
            _free_seats(booking, Booking.Status.EXPIRED)
            count += 1
        release_locks(booking)
    return count

def create_reschedule_request(user, booking_id, new_show_id, seat_ids):
    history = None
    redis_keys = []

    try:
        with transaction.atomic():
            booking = (
                Booking.objects
                .select_for_update()
                .select_related("show")
                .get(pk=booking_id, user=user)
                )

            new_show = _validate_reschedule_target(
                booking,
                new_show_id
            )

            pending_exists = booking.reschedule_history.filter(
                status=RescheduleHistory.Status.PENDING,
                expires_at__gt=timezone.now()
            ).exists()

            if pending_exists:
                raise BookingError(
                    "You already have a pending reschedule request.",
                    409
                )

            old_booking_seats = list(
                booking.booking_seats.filter(
                    is_active=True
                ).select_related("show_seat", "show_seat__seat")
            )

            if not old_booking_seats:
                raise BookingError(
                    "No active seats found for this booking.",
                    409
                )

            new_seats = _validate_reschedule_seats(
                new_show,
                seat_ids
            )

            # Lock replacement seat rows and check availability again.
            locked_seats = list(
                ShowSeat.objects
                .select_for_update()
                .filter(
                    pk__in=[seat.id for seat in new_seats],
                    show=new_show,
                    status=ShowSeat.Status.AVAILABLE
                )
            )

            if len(locked_seats) != len(new_seats):
                raise BookingError(
                    "One or more replacement seats are no longer available.",
                    409
                )

            prices = {
                price.category_id: price.price
                for price in new_show.prices.all()
            }

            if any(
                seat.seat.category_id not in prices
                for seat in new_seats
            ):
                raise BookingError(
                    "Some replacement seats have no configured price.",
                    400
                )

            new_amount = sum(
                prices[seat.seat.category_id]
                for seat in new_seats
            )

            old_amount = booking.total_amount
            price_difference = new_amount - old_amount

            hold_seconds = settings.BOOKING_HOLD_MINUTES * 60
            expires_at = timezone.now() + timedelta(seconds=hold_seconds)

            history = RescheduleHistory.objects.create(
                booking=booking,
                old_show=booking.show,
                new_show=new_show,
                old_seats=[
                    item.show_seat_id for item in old_booking_seats
                ],
                new_seats=[
                    seat.id for seat in locked_seats
                ],
                old_amount=old_amount,
                new_amount=new_amount,
                price_difference=price_difference,
                expires_at=expires_at
            )

            # Acquire temporary Redis locks using this history's token.
            redis_keys = _acquire_reschedule_locks(
                new_show.id,
                [seat.id for seat in locked_seats],
                history.lock_token,
                hold_seconds
            )

            # Mark replacement seats HELD in the database.
            ShowSeat.objects.filter(
                pk__in=[seat.id for seat in locked_seats]
            ).update(status=ShowSeat.Status.HELD)

            broadcast_seats(
                new_show.id,
                [seat.id for seat in locked_seats]
            )

    except Booking.DoesNotExist:
        raise BookingError("Booking not found.", 404)

    except Exception:
        # If the database transaction fails, release any Redis locks acquired.
        if redis_keys and history:
            _release_keys(redis_keys, history.lock_token)
        raise

    return history

def complete_reschedule(history_id):
    with transaction.atomic():

        # Lock the reschedule request.
        try:
            history = (
                RescheduleHistory.objects
                .select_for_update()
                .get(pk=history_id)
            )
        except RescheduleHistory.DoesNotExist:
            raise BookingError("Reschedule request not found.", 404)

        if history.status != RescheduleHistory.Status.PENDING:
            raise BookingError("Reschedule request is not pending.", 409)

        if not history.expires_at or history.expires_at <= timezone.now():
            raise BookingError("Reschedule request has expired.", 409)

        # Lock the original booking.
        booking = (
            Booking.objects
            .select_for_update()
            .get(pk=history.booking_id)
        )

        if booking.status != Booking.Status.CONFIRMED:
            raise BookingError("Original booking is no longer confirmed.", 409)

        # Get the original active booking seats.
        old_booking_seats = list(
            BookingSeat.objects
            .filter(booking=booking, is_active=True)
        )

        if not old_booking_seats:
            raise BookingError("Original booking seats not found.", 409)

        old_seat_ids = [item.show_seat_id for item in old_booking_seats]

        # Lock old and replacement ShowSeat rows.
        seat_rows = list(
            ShowSeat.objects
            .select_for_update()
            .select_related("seat", "seat__category")
            .filter(
                pk__in=old_seat_ids + history.new_seats
            )
        )

        seat_map = {seat.id: seat for seat in seat_rows}

        if len(seat_map) != len(old_seat_ids) + len(history.new_seats):
            raise BookingError("Some booking seats could not be found.", 409)

        new_seats = [seat_map[seat_id] for seat_id in history.new_seats]

        if any(
            seat.show_id != history.new_show_id
            or seat.status != ShowSeat.Status.HELD
            for seat in new_seats
        ):
            raise BookingError("Replacement seats are no longer held.", 409)

        # Verify that Redis locks still belong to this reschedule.
        try:
            redis = get_redis()
            keys = [
                _key(history.new_show_id, seat_id)
                for seat_id in history.new_seats
            ]

            tokens = redis.mget(keys)

            if any(token != str(history.lock_token) for token in tokens):
                raise BookingError(
                    "Replacement seat locks have expired. Please try again.",
                    409
                )

        except redis.exceptions.RedisError:
            raise BookingError(
                "Seat locking service is temporarily unavailable.",
                503
            )

        # Calculate replacement seat prices.
        prices = {
            price.category_id: price.price
            for price in history.new_show.prices.all()
        }

        # Release original seats.
        BookingSeat.objects.filter(
            booking=booking,
            is_active=True
        ).update(is_active=False)

        for seat_id in old_seat_ids:
            seat_map[seat_id].status = ShowSeat.Status.AVAILABLE
            seat_map[seat_id].save(update_fields=["status"])

        # Confirm replacement seats.
        for seat in new_seats:
            seat.status = ShowSeat.Status.BOOKED
            seat.save(update_fields=["status"])

            BookingSeat.objects.create(
                booking=booking,
                show_seat=seat,
                price=prices[seat.seat.category_id],
                is_active=True
            )

        # Update the existing booking.
        booking.show = history.new_show
        booking.total_amount = history.new_amount
        booking.save(update_fields=["show", "total_amount"])

        history.status = RescheduleHistory.Status.COMPLETED
        history.save(update_fields=["status"])

        # Broadcast both show updates and release Redis locks after commit.
        broadcast_seats(history.old_show_id, old_seat_ids)
        broadcast_seats(history.new_show_id, history.new_seats)

        transaction.on_commit(
            lambda: _release_keys(keys, history.lock_token),
            robust=True
        )

    booking.refresh_from_db()
    return booking

def _validate_reschedule_target(booking, new_show_id):
    """Validate whether a confirmed booking can move to the requested show."""

    if booking.status != Booking.Status.CONFIRMED:
        raise BookingError(
            "Only confirmed bookings can be rescheduled.",
            409
        )

    if booking.show.start_time - timezone.now() < timedelta(
        hours=CANCEL_BEFORE_HOURS
    ):
        raise BookingError(
            "Bookings can only be rescheduled at least 2 hours before the show.",
            409
        )

    try:
        new_show = Show.objects.select_related(
            "movie",
            "event"
        ).get(
            pk=new_show_id,
            is_active=True
        )
    except Show.DoesNotExist:
        raise BookingError("Replacement show not found.", 404)

    if new_show.start_time <= timezone.now():
        raise BookingError(
            "The replacement show has already started.",
            400
        )

    # A movie booking can only move to the same movie.
    if booking.show.movie_id:
        if new_show.movie_id != booking.show.movie_id:
            raise BookingError(
                "You can only reschedule to another show of the same movie."
            )

    # An event booking can only move to the same event.
    elif booking.show.event_id:
        if new_show.event_id != booking.show.event_id:
            raise BookingError(
                "You can only reschedule to another show of the same event."
            )

    return new_show

def _validate_reschedule_seats(new_show, seat_ids):
    """Validate seats selected for the replacement show."""

    seat_ids = list(seat_ids)

    if not seat_ids:
        raise BookingError("Please select at least one seat.", 400)

    if len(seat_ids) != len(set(seat_ids)):
        raise BookingError("Duplicate seats are not allowed.", 400)

    if len(seat_ids) > MAX_SEATS:
        raise BookingError(
            f"You can select a maximum of {MAX_SEATS} seats.",
            400
        )

    seats = list(
        ShowSeat.objects
        .select_related("seat", "seat__category")
        .filter(
            show=new_show,
            id__in=seat_ids,
            status=ShowSeat.Status.AVAILABLE
        )
    )

    if len(seats) != len(seat_ids):
        raise BookingError(
            "One or more selected seats are unavailable.",
            409
        )

    return seats