
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.db import transaction

from apps.shows.models import Show, ShowPrice, ShowSeat


class Command(BaseCommand):
    help = "Attach ground-event tickets and prices to existing event shows."

    EVENT_PRICES = {
        "FanPit Left": Decimal("14000.00"),
        "FanPit Right": Decimal("14000.00"),
        "VVIP": Decimal("9000.00"),
        "VIP": Decimal("5000.00"),
    }

    @transaction.atomic
    def handle(self, *args, **options):
        shows = (
            Show.objects
            .filter(event__isnull=False)
            .select_related("event", "screen")
            .order_by("id")
        )

        total_shows = shows.count()

        if not total_shows:
            self.stdout.write(
                self.style.WARNING("No event shows found.")
            )
            return

        self.stdout.write(
            f"Preparing inventory for {total_shows} event shows."
        )

        for show in shows:
            self.stdout.write(
                f"\nSHOW {show.id}: {show.event.title} | "
                f"Screen: {show.screen.name}"
            )

            categories = {
                category.name: category
                for category in show.screen.categories.filter(
                    name__in=self.EVENT_PRICES.keys()
                )
            }

            if set(categories) != set(self.EVENT_PRICES):
                raise ValueError(
                    f"Missing event categories on screen "
                    f"{show.screen_id} for show {show.id}."
                )

            # Add prices without changing existing prices.
            for name, amount in self.EVENT_PRICES.items():
                ShowPrice.objects.get_or_create(
                    show=show,
                    category=categories[name],
                    defaults={"price": amount},
                )

            # Add ShowSeat records only for the new event tickets.
            event_seats = show.screen.seats.filter(
                category__name__in=self.EVENT_PRICES.keys()
            )

            ShowSeat.objects.bulk_create(
                [
                    ShowSeat(show=show, seat=seat)
                    for seat in event_seats
                ],
                ignore_conflicts=True,
            )

            # Report the final inventory by category.
            for name in self.EVENT_PRICES:
                category = categories[name]

                count = ShowSeat.objects.filter(
                    show=show,
                    seat__category=category,
                ).count()

                price = ShowPrice.objects.get(
                    show=show,
                    category=category,
                ).price

                self.stdout.write(
                    f"  {name}: {count} tickets | ₹{price}"
                )

        self.stdout.write(
            self.style.SUCCESS(
                "\nEvent show inventory setup completed."
            )
        )
