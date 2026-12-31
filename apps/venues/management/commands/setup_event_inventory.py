
from django.core.management.base import BaseCommand
from django.db import transaction

from apps.venues.models import Screen, SeatCategory, Seat


class Command(BaseCommand):
    help = "Create separate 100-ticket ground-event inventory on every screen."

    EVENT_CATEGORIES = {
        "FanPit Left": {
            "quantity": 20,
            "row": "FL",
        },
        "FanPit Right": {
            "quantity": 20,
            "row": "FR",
        },
        "VVIP": {
            "quantity": 20,
            "row": "VV",
        },
        "VIP": {
            "quantity": 40,
            "row": "VP",
        },
    }

    @transaction.atomic
    def handle(self, *args, **options):
        screens = Screen.objects.all().order_by("id")

        if not screens.exists():
            self.stdout.write(self.style.ERROR("No screens found."))
            return

        for screen in screens:
            self.stdout.write(
                f"\nSetting up event inventory: {screen.name}"
            )

            for category_name, config in self.EVENT_CATEGORIES.items():
                category, created = SeatCategory.objects.get_or_create(
                    screen=screen,
                    name=category_name,
                )

                if created:
                    self.stdout.write(
                        self.style.SUCCESS(
                            f"Created category: {category_name}"
                        )
                    )
                else:
                    self.stdout.write(
                        f"Category already exists: {category_name}"
                    )

                row = config["row"]
                quantity = config["quantity"]

                existing_numbers = set(
                    Seat.objects.filter(
                        screen=screen,
                        category=category,
                        row=row,
                    ).values_list("number", flat=True)
                )

                new_seats = [
                    Seat(
                        screen=screen,
                        category=category,
                        row=row,
                        number=number,
                    )
                    for number in range(1, quantity + 1)
                    if number not in existing_numbers
                ]

                if new_seats:
                    Seat.objects.bulk_create(
                        new_seats,
                        ignore_conflicts=True,
                    )

                actual_count = Seat.objects.filter(
                    screen=screen,
                    category=category,
                ).count()

                self.stdout.write(
                    f"  {category_name}: {actual_count}/{quantity} tickets"
                )

                if actual_count != quantity:
                    self.stdout.write(
                        self.style.WARNING(
                            f"  Check inventory for {category_name}."
                        )
                    )

        self.stdout.write(
            self.style.SUCCESS(
                "\nEvent inventory setup completed."
            )
        )
