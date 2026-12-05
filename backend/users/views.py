from rest_framework import generics, permissions

from .models import Profile
from .serializers import RegisterSerializer, UserSerializer


class RegisterView(generics.CreateAPIView):
    """POST /api/auth/register/ - create an account (participant or organizer)."""

    serializer_class = RegisterSerializer
    permission_classes = [permissions.AllowAny]
    authentication_classes = []


class MeView(generics.RetrieveUpdateAPIView):
    """GET / PATCH /api/auth/me/ - the logged-in user's own account."""

    serializer_class = UserSerializer
    permission_classes = [permissions.IsAuthenticated]
    http_method_names = ["get", "patch", "head", "options"]

    def get_object(self):
        # Users created before the Profile model existed may not have one yet.
        Profile.objects.get_or_create(user=self.request.user)
        return self.request.user
