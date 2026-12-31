
from django.conf import settings
from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):  # keeps Django's username and password features
    class Role(models.TextChoices):  # the only allowed roles
        USER = "USER", "User"
        ORGANIZER = "ORGANIZER", "Organizer"

    email = models.EmailField(unique=True)  # no two accounts share an email
    role = models.CharField(max_length=20, choices=Role.choices, default=Role.USER)
    phone = models.CharField(max_length=15, blank=True)  # optional


class OrganizerProfile(models.Model):
    user = models.OneToOneField(             # one user, one profile
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,            # delete profile with its user
        related_name="organizer_profile",    # allows user.organizer_profile
    )
    organization_name = models.CharField(max_length=150)
    is_approved = models.BooleanField(default=False)  # admin approves first
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.organization_name  # name shown in Admin