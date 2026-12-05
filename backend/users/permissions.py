from rest_framework.permissions import BasePermission


def get_role(user):
    """Return the user's role, or None for anonymous users / missing profile."""
    if not user or not user.is_authenticated:
        return None
    profile = getattr(user, "profile", None)
    return profile.role if profile else None


class IsOrganizer(BasePermission):
    message = "Only organizers can do this."

    def has_permission(self, request, view):
        return get_role(request.user) == "organizer"


class IsParticipant(BasePermission):
    message = "Only participants can do this."

    def has_permission(self, request, view):
        return get_role(request.user) == "participant"
