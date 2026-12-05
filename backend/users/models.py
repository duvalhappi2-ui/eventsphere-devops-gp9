from django.conf import settings
from django.db import models


class Profile(models.Model):
    """Extra information about a user. Created automatically by a signal."""

    class Role(models.TextChoices):
        PARTICIPANT = "participant", "Participant"
        ORGANIZER = "organizer", "Organizer"

    class Language(models.TextChoices):
        ENGLISH = "en", "English"
        FRENCH = "fr", "French"

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="profile"
    )
    role = models.CharField(
        max_length=20, choices=Role.choices, default=Role.PARTICIPANT
    )
    phone = models.CharField(max_length=30, blank=True)
    preferred_language = models.CharField(
        max_length=2, choices=Language.choices, default=Language.ENGLISH
    )

    def __str__(self):
        return f"{self.user.username} ({self.role})"
