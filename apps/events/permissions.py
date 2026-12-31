from rest_framework.permissions import SAFE_METHODS, BasePermission


class IsApprovedOrganizerOrReadOnly(BasePermission):
    message = "Only an approved organizer can change their own events."

    def has_permission(self, request, view):
        if request.method in SAFE_METHODS:  # GET only reads
            return True
        profile = getattr(request.user, "organizer_profile", None)
        return bool(profile and profile.is_approved and request.user.role == "ORGANIZER")

    def has_object_permission(self, request, view, obj):  # checks one event
        if request.method in SAFE_METHODS:
            return True
        return obj.organizer.user_id == request.user.id  # must be the owner