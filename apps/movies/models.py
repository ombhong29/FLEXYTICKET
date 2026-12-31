
from django.db import models


class Movie(models.Model):
    class Certification(models.TextChoices):
        U = "U", "U"
        UA7 = "UA7+", "UA 7+"
        UA13 = "UA13+", "UA 13+"
        UA16 = "UA16+", "UA 16+"
        A = "A", "A"
        S = "S", "S"

    class Format(models.TextChoices):
        TWO_D = "2D", "2D"
        THREE_D = "3D", "3D"
        IMAX = "IMAX", "IMAX"
        FOUR_DX = "4DX", "4DX"
        DOLBY = "DOLBY", "Dolby Cinema"

    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    language = models.CharField(max_length=50)
    genre = models.CharField(max_length=50)
    duration_minutes = models.PositiveIntegerField()
    release_date = models.DateField()
    poster = models.ImageField(
        upload_to="movies/",
        blank=True
    )

    # Additional movie information
    tagline = models.CharField(max_length=255, blank=True)

    certification = models.CharField(
        max_length=10,
        choices=Certification.choices,
        blank=True
    )

    trailer_url = models.URLField(blank=True)

    formats = models.JSONField(default=list, blank=True)

    is_now_showing = models.BooleanField(default=False)
    allow_resale = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["-release_date", "id"]

    @property
    def duration_display(self):
        hours, minutes = divmod(self.duration_minutes, 60)

        if hours and minutes:
            return f"{hours} hr {minutes} min"
        elif hours:
            return f"{hours} hr"
        return f"{minutes} min"


    def __str__(self):
        return self.title
