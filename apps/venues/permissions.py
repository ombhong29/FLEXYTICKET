
from rest_framework.permissions import BasePermission


class IsApprovedOrganizerOrStaff(BasePermission):

    message = "Only an approved organizer can perform this action."

    def has_permission(self, request, view):
        user = request.user

        # Check authentication
        if not user or not user.is_authenticated:
            return False

        # Allow admin/staff
        if user.is_staff:
            return True

        # Check organizer role
        if user.role != "ORGANIZER":
            return False

        # Check organizer profile and approval
        try:
            return user.organizer_profile.is_approved
        except user.__class__.DoesNotExist:
            return False
        except AttributeError:
            return False
