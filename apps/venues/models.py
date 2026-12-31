from django.db import models


class Venue(models.Model):
    # empty owner = a cinema or hall managed by the admin
    owner = models.ForeignKey(
        "accounts.OrganizerProfile", on_delete=models.CASCADE,
        null=True, blank=True, related_name="venues",
    )
    name = models.CharField(max_length=150)
    city = models.CharField(max_length=80)
    address = models.TextField()

    class Meta:
        ordering = ["name", "id"]

    def __str__(self):
        return f"{self.name}, {self.city}"


class Screen(models.Model):
    venue = models.ForeignKey(Venue, on_delete=models.CASCADE, related_name="screens")
    name = models.CharField(max_length=80)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["venue", "name"], name="unique_screen_in_venue")
        ]

    def __str__(self):
        return f"{self.venue.name} - {self.name}"


class SeatCategory(models.Model):
    screen = models.ForeignKey(Screen, on_delete=models.CASCADE, related_name="categories")
    name = models.CharField(max_length=50)

    class Meta:
        verbose_name_plural = "seat categories"
        constraints = [
            models.UniqueConstraint(fields=["screen", "name"], name="unique_category_in_screen")
        ]

    def __str__(self):
        return f"{self.screen} - {self.name}"


class Seat(models.Model):
    screen = models.ForeignKey(Screen, on_delete=models.CASCADE, related_name="seats")
    category = models.ForeignKey(SeatCategory, on_delete=models.CASCADE, related_name="seats")
    row = models.CharField(max_length=2)
    number = models.PositiveIntegerField()

    class Meta:
        ordering = ["row", "number"]
        constraints = [  # no two A1 seats in one screen
            models.UniqueConstraint(fields=["screen", "row", "number"], name="unique_seat_in_screen")
        ]

    def __str__(self):
        return f"{self.row}{self.number}"

class VenueOrganizer(models.Model):
    venue = models.ForeignKey(
        Venue,
        on_delete=models.CASCADE,
        related_name="authorized_organizers",
    )
    organizer = models.ForeignKey(
        "accounts.OrganizerProfile",
        on_delete=models.CASCADE,
        related_name="authorized_venues",
    )
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["venue", "organizer"],
                name="unique_venue_organizer",
            )
        ]

    def __str__(self):
        return f"{self.organizer} - {self.venue}"