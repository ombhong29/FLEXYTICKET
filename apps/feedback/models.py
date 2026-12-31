from django.conf import settings
from django.db import models
from django.core.validators import MinValueValidator, MaxValueValidator
from django.core.exceptions import ValidationError

class Feedback(models.Model):

    class FeedbackType(models.TextChoices):
        PLATFORM = "PLATFORM", "Platform Feedback"
        MOVIE = "MOVIE", "Movie Review"
        EVENT = "EVENT", "Event Review"

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending Review"
        APPROVED = "APPROVED", "Approved"
        REJECTED = "REJECTED", "Rejected"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="feedbacks"
    )

    feedback_type = models.CharField(
        max_length=10,
        choices=FeedbackType.choices
    )

    movie = models.ForeignKey(
        "movies.Movie",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="reviews"
    )

    event = models.ForeignKey(
        "events.Event",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="reviews"
    )

    booking = models.ForeignKey(
        "bookings.Booking",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="feedbacks"
    )

    def clean(self):
        super().clean()

        if self.feedback_type == self.FeedbackType.PLATFORM:
            if self.movie or self.event or self.booking:
                raise ValidationError(
                    "Platform feedback cannot be linked to a movie, event or booking."
                )

        elif self.feedback_type == self.FeedbackType.MOVIE:
            if not self.movie:
                raise ValidationError(
                    "Movie reviews must be linked to a movie."
                )

            if self.event:
                raise ValidationError(
                    "Movie reviews cannot be linked to an event."
                )

        elif self.feedback_type == self.FeedbackType.EVENT:
            if not self.event:
                raise ValidationError(
                    "Event reviews must be linked to an event."
                )

            if self.movie:
                raise ValidationError(
                    "Event reviews cannot be linked to a movie."
                )

    comment = models.TextField()

    rating = models.PositiveSmallIntegerField(
    default=5,
    validators=[
        MinValueValidator(0),
        MaxValueValidator(5),
    ]
    )

    status = models.CharField(
        max_length=10,
        choices=Status.choices,
        default=Status.PENDING
    )

    created_at = models.DateTimeField(auto_now_add=True)

    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.user} - {self.feedback_type} ({self.rating}/5)"