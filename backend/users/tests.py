from django.contrib.auth import get_user_model
from django.test import RequestFactory
from rest_framework import status
from rest_framework.test import APITestCase

from .models import Profile
from .permissions import IsOrganizer, IsParticipant

User = get_user_model()
PASSWORD = "Str0ng-Passw0rd!"


class ProfileSignalTests(APITestCase):
    def test_profile_created_with_defaults(self):
        user = User.objects.create_user("alice", password=PASSWORD)
        self.assertEqual(user.profile.role, Profile.Role.PARTICIPANT)
        self.assertEqual(user.profile.preferred_language, "en")


class AuthApiTests(APITestCase):
    def register(self, **extra):
        data = {"username": "bob", "email": "bob@example.com", "password": PASSWORD}
        data.update(extra)
        return self.client.post("/api/auth/register/", data)

    def login(self, username="bob"):
        return self.client.post(
            "/api/auth/login/", {"username": username, "password": PASSWORD}
        )

    def test_register_participant_by_default(self):
        response = self.register()
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["role"], "participant")
        self.assertNotIn("password", response.data)

    def test_register_organizer(self):
        response = self.register(role="organizer", preferred_language="fr")
        self.assertEqual(response.data["role"], "organizer")
        self.assertEqual(User.objects.get(username="bob").profile.preferred_language, "fr")

    def test_register_rejects_weak_password_and_bad_role(self):
        self.assertEqual(self.register(password="123").status_code, 400)
        self.assertEqual(self.register(role="mentor").status_code, 400)

    def test_login_refresh_and_me(self):
        self.register()
        tokens = self.login().data
        self.assertIn("access", tokens)
        self.assertIn("refresh", tokens)

        refreshed = self.client.post("/api/auth/refresh/", {"refresh": tokens["refresh"]})
        self.assertEqual(refreshed.status_code, status.HTTP_200_OK)

        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")
        me = self.client.get("/api/auth/me/")
        self.assertEqual(me.status_code, status.HTTP_200_OK)
        self.assertEqual(me.data["username"], "bob")

    def test_login_wrong_password(self):
        self.register()
        response = self.client.post(
            "/api/auth/login/", {"username": "bob", "password": "wrong"}
        )
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_me_requires_auth(self):
        self.assertEqual(self.client.get("/api/auth/me/").status_code, 401)

    def test_patch_me_updates_profile_but_not_role(self):
        self.register()
        user = User.objects.get(username="bob")
        self.client.force_authenticate(user)
        response = self.client.patch(
            "/api/auth/me/",
            {"phone": "+237600000000", "preferred_language": "fr", "role": "organizer",
             "first_name": "Bob"},
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        user.refresh_from_db()
        self.assertEqual(user.first_name, "Bob")
        self.assertEqual(user.profile.phone, "+237600000000")
        self.assertEqual(user.profile.preferred_language, "fr")
        self.assertEqual(user.profile.role, "participant")

    def test_me_creates_missing_profile(self):
        user = User.objects.create_user("old", password=PASSWORD)
        user.profile.delete()
        user = User.objects.get(pk=user.pk)
        self.client.force_authenticate(user)
        self.assertEqual(self.client.get("/api/auth/me/").data["role"], "participant")


class PermissionTests(APITestCase):
    def check(self, permission, user):
        request = RequestFactory().get("/")
        request.user = user
        return permission().has_permission(request, None)

    def test_role_permissions(self):
        participant = User.objects.create_user("p", password=PASSWORD)
        organizer = User.objects.create_user("o", password=PASSWORD)
        organizer.profile.role = "organizer"
        organizer.profile.save()

        self.assertTrue(self.check(IsOrganizer, organizer))
        self.assertFalse(self.check(IsOrganizer, participant))
        self.assertTrue(self.check(IsParticipant, participant))
        self.assertFalse(self.check(IsParticipant, organizer))
