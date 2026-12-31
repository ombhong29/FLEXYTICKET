from rest_framework.permissions import BasePermission

from .models import User


class IsOrganizer(BasePermission):
    message = "Only organizers can use this."

    def has_permission(self, request, view):  # True allows, False blocks
        return request.user.is_authenticated and request.user.role == User.Role.ORGANIZER