
from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import User, OrganizerProfile
from apps.events.models import Category, Event
from apps.venues.models import Venue, Screen, SeatCategory, Seat
from apps.shows.models import Show, ShowSeat
from apps.bookings.models import Booking, BookingSeat
from apps.resale.models import ResaleListing
from unittest.mock import patch

class ResaleListingTests(TestCase):

    def setUp(self):
        # 1. Create customer
        self.user = User.objects.create_user(
            username="customer",
            email="customer@example.com",
            password="testpassword123",
        )

        # 2. Create organizer
        organizer_user = User.objects.create_user(
            username="organizer",
            email="organizer@example.com",
            password="testpassword123",
            role=User.Role.ORGANIZER,
        )

        organizer = OrganizerProfile.objects.create(
            user=organizer_user,
            organization_name="Test Organization",
            is_approved=True,
        )

        # 3. Create event
        category = Category.objects.create(name="Music")

        self.event = Event.objects.create(
            organizer=organizer,
            category=category,
            title="Test Music Event",
            description="Test event for resale",
            city="Nagpur",
            is_published=True,
            allow_resale=True,
        )

        # 4. Create venue and seat
        venue = Venue.objects.create(
            name="Test Venue",
            city="Nagpur",
            address="Test Address",
        )

        screen = Screen.objects.create(
            venue=venue,
            name="Screen 1",
        )

        seat_category = SeatCategory.objects.create(
            screen=screen,
            name="Premium",
        )

        seat = Seat.objects.create(
            screen=screen,
            category=seat_category,
            row="A",
            number=1,
        )

        # 5. Create future event show
        start_time = timezone.now() + timedelta(days=2)

        self.show = Show.objects.create(
            event=self.event,
            screen=screen,
            start_time=start_time,
            end_time=start_time + timedelta(hours=3),
        )

        # 6. Create booked seat
        self.show_seat = ShowSeat.objects.create(
            show=self.show,
            seat=seat,
            status=ShowSeat.Status.BOOKED,
        )

        # 7. Create confirmed booking
        self.booking = Booking.objects.create(
            user=self.user,
            show=self.show,
            status=Booking.Status.CONFIRMED,
            total_amount=300,
            expires_at=timezone.now() + timedelta(minutes=10),
        )

        self.booking_seat = BookingSeat.objects.create(
            booking=self.booking,
            show_seat=self.show_seat,
            price=300,
            is_active=True,
        )

        self.client.force_login(self.user)

        self.url = reverse(
            "create-resale-listing",
            args=[self.booking_seat.id],
        )

    def test_confirmed_event_ticket_can_be_listed(self):
        response = self.client.post(self.url)

        self.assertEqual(response.status_code, 302)

        self.assertTrue(
            ResaleListing.objects.filter(
                booking_seat=self.booking_seat,
                status=ResaleListing.Status.ACTIVE,
            ).exists()
        )

    def test_event_with_resale_disabled_cannot_be_listed(self):
        self.event.allow_resale = False
        self.event.save(update_fields=["allow_resale"])

        response = self.client.post(self.url)

        self.assertEqual(response.status_code, 302)
        self.assertFalse(
            ResaleListing.objects.filter(
                booking_seat=self.booking_seat
            ).exists()
        )

    def test_pending_booking_cannot_be_listed(self):
        self.booking.status = Booking.Status.PENDING
        self.booking.save(update_fields=["status"])

        response = self.client.post(self.url)

        self.assertEqual(response.status_code, 302)
        self.assertFalse(
            ResaleListing.objects.filter(
                booking_seat=self.booking_seat
            ).exists()
        )

    def test_inactive_booking_seat_cannot_be_listed(self):
        self.booking_seat.is_active = False
        self.booking_seat.save(update_fields=["is_active"])

        response = self.client.post(self.url)

        self.assertEqual(response.status_code, 302)
        self.assertFalse(
            ResaleListing.objects.filter(
                booking_seat=self.booking_seat
            ).exists()
        )

    def test_seat_not_booked_cannot_be_listed(self):
        self.show_seat.status = ShowSeat.Status.AVAILABLE
        self.show_seat.save(update_fields=["status"])

        response = self.client.post(self.url)

        self.assertEqual(response.status_code, 302)
        self.assertFalse(
            ResaleListing.objects.filter(
                booking_seat=self.booking_seat
            ).exists()
        )

    def test_duplicate_active_listing_is_prevented(self):
        ResaleListing.objects.create(
            seller=self.user,
            booking_seat=self.booking_seat,
            resale_price=300,
        )

        response = self.client.post(self.url)

        self.assertEqual(response.status_code, 302)

        self.assertEqual(
            ResaleListing.objects.filter(
                booking_seat=self.booking_seat,
                status=ResaleListing.Status.ACTIVE,
            ).count(),
            1,
        )
    
    def test_cancelling_booking_cancels_active_resale_listing(self):
        from apps.bookings.services import cancel_booking

        # First list the event ticket.
        listing = ResaleListing.objects.create(
            seller=self.user,
            booking_seat=self.booking_seat,
            resale_price=300,
        )

        # Mock external Redis and WebSocket operations.
        with patch("apps.bookings.services.release_locks"), \
             patch("apps.bookings.services.broadcast_seats"):

            cancel_booking(self.booking.id, self.user)

        # Refresh records from the database.
        listing.refresh_from_db()
        self.booking.refresh_from_db()
        self.booking_seat.refresh_from_db()
        self.show_seat.refresh_from_db()

        # Verify cancellation results.
        self.assertEqual(
            listing.status,
            ResaleListing.Status.CANCELLED,
        )

        self.assertEqual(
            self.booking.status,
            Booking.Status.CANCELLED,
        )

        self.assertFalse(self.booking_seat.is_active)

        self.assertEqual(
            self.show_seat.status,
            ShowSeat.Status.AVAILABLE,
        )

