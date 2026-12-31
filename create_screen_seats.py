
from django.db import transaction
from apps.venues.models import Screen, SeatCategory, Seat

screen = Screen.objects.get(
    venue__name="Flexi Cinema",
    name="Screen 2"
)

layout = [
    ("Recliner", ["A", "B"], 5),
    ("Classic", ["C", "D"], 10),
    ("Prime Plus", ["E", "F", "G"], 10),
    ("Prime", ["H", "I", "J", "K"], 10),
]

with transaction.atomic():
    for category_name, rows, seats_per_row in layout:

        category, created = SeatCategory.objects.get_or_create(
            screen=screen,
            name=category_name
        )

        for row in rows:
            for number in range(1, seats_per_row + 1):
                Seat.objects.get_or_create(
                    screen=screen,
                    category=category,
                    row=row,
                    number=number
                )

print("\nSCREEN:", screen)
print("TOTAL SEATS:", screen.seats.count())

for category in screen.categories.all():
    print(
        category.name,
        "| Seats:", category.seats.count()
    )
