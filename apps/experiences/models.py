from django.db import models


class Experience(models.Model):
    title = models.CharField(max_length=150)
    description = models.TextField(blank=True)

    poster = models.ImageField(
        upload_to="experiences/",
        blank=True,
        null=True
    )

    movies = models.ManyToManyField(
        "movies.Movie",
        blank=True,
        related_name="experiences"
    )

    events = models.ManyToManyField(
        "events.Event",
        blank=True,
        related_name="experiences"
    )

    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["title"]

    def __str__(self):
        return self.title