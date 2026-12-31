from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.utils import timezone


class Show(models.Model):
    movie = models.ForeignKey(  # PROTECT: can't delete a movie that has shows
        "movies.Movie", on_delete=models.PROTECT, null=True, blank=True, related_name="shows"
    )
    event = models.ForeignKey(
        "events.Event", on_delete=models.PROTECT, null=True, blank=True, related_name="shows"
    )
    screen = models.ForeignKey("venues.Screen", on_delete=models.PROTECT, related_name="shows")
    class Format(models.TextChoices):
        TWO_D = "2D", "2D"
        THREE_D = "3D", "3D"
        IMAX = "IMAX", "IMAX"
        FOUR_DX = "4DX", "4DX"

    format = models.CharField(
            max_length=4,
            choices=Format.choices,
            default=Format.TWO_D,
        )
    start_time = models.DateTimeField(db_index=True)
    end_time = models.DateTimeField()
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["start_time", "id"]
        constraints = [
            models.CheckConstraint(  # a movie or an event, never both
                condition=Q(movie__isnull=False, event__isnull=True)
                | Q(movie__isnull=True, event__isnull=False),
                name="show_has_movie_or_event",
            ),
            models.CheckConstraint(
                condition=Q(end_time__gt=models.F("start_time")),
                name="show_ends_after_start",
            ),
        ]

    def clean(self):  # one screen can't run two shows at once
        if not (self.screen_id and self.start_time and self.end_time):
            return
        overlapping = Show.objects.filter(
            screen_id=self.screen_id,
            is_active=True,
            start_time__lt=self.end_time,
            end_time__gt=self.start_time,
        ).exclude(pk=self.pk)
        if self.is_active and overlapping.exists():
            raise ValidationError("This screen already has a show at that time.")

    def __str__(self):
        title = self.movie or self.event
        return f"{title} at {timezone.localtime(self.start_time):%d %b %Y %H:%M}"


class ShowPrice(models.Model):
    show = models.ForeignKey(Show, on_delete=models.CASCADE, related_name="prices")
    category = models.ForeignKey("venues.SeatCategory", on_delete=models.PROTECT)
    price = models.DecimalField(max_digits=8, decimal_places=2)  # exact money values

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["show", "category"], name="one_price_per_category"),
            models.CheckConstraint(condition=Q(price__gte=0), name="price_not_negative"),
        ]


class ShowSeat(models.Model):
    class Status(models.TextChoices):
        AVAILABLE = "AVAILABLE", "Available"
        HELD = "HELD", "Held"          # <- add this line
        BOOKED = "BOOKED", "Booked"
        BLOCKED = "BLOCKED", "Blocked"

    show = models.ForeignKey(Show, on_delete=models.CASCADE, related_name="show_seats")
    seat = models.ForeignKey("venues.Seat", on_delete=models.PROTECT)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.AVAILABLE)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["show", "seat"], name="unique_seat_per_show")
        ]