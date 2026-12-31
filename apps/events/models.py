from django.db import models


class Category(models.Model):
    name = models.CharField(max_length=80, unique=True)

    class Meta:
        ordering = ["name"]
        verbose_name_plural = "categories"

    def __str__(self):
        return self.name


class Event(models.Model):
    organizer = models.ForeignKey(  # one organizer, many events
        "accounts.OrganizerProfile", on_delete=models.CASCADE, related_name="events"
    )
    category = models.ForeignKey(  # PROTECT: can't delete a category in use
        Category, on_delete=models.PROTECT, related_name="events"
    )
    title = models.CharField(max_length=200)
    description = models.TextField()
    city = models.CharField(max_length=80, db_index=True)  # index: faster search
    poster = models.ImageField(upload_to="events/", blank=True)
    is_published = models.BooleanField(default=False)  # draft until published
    allow_showtime_change = models.BooleanField(default=False)  # used in Phase 9
    allow_resale = models.BooleanField(default=False)  # used in Phase 10
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]

    def __str__(self):
        return self.title