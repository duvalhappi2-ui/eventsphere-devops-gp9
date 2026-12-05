"""Small helpers shared by the tests of several apps."""
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.utils import timezone

from events.models import Event

User = get_user_model()


def make_user(username, role="participant"):
    user = User.objects.create_user(username, password="Str0ng-Passw0rd!")
    user.profile.role = role
    user.profile.save()
    return user


def make_event(organizer, **extra):
    start = timezone.now() + timedelta(days=7)
    data = {
        "title": "DevOps Meetup",
        "location": "Douala",
        "start_date": start,
        "end_date": start + timedelta(hours=3),
        "capacity": 50,
        "status": Event.Status.PUBLISHED,
        "organizer": organizer,
    }
    data.update(extra)
    return Event.objects.create(**data)
