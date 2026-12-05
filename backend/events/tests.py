from datetime import timedelta

from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from .models import Event

User = get_user_model()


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


class EventApiTests(APITestCase):
    def setUp(self):
        self.organizer = User.objects.create_user("org", password="pass12345")
        self.event = make_event(self.organizer)

    def test_defaults_are_free_and_standard(self):
        self.assertEqual(self.event.price, 0)
        self.assertEqual(self.event.event_type, Event.EventType.STANDARD)

    def test_list_events(self):
        response = self.client.get("/api/events/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data[0]["title"], "DevOps Meetup")
        self.assertIn("price", response.data[0])

    def test_search_and_filter(self):
        make_event(self.organizer, title="Mentoring Day", event_type="mentorship")
        response = self.client.get("/api/events/?search=Mentoring")
        self.assertEqual(len(response.data), 1)
        response = self.client.get("/api/events/?event_type=mentorship")
        self.assertEqual(len(response.data), 1)

    def test_create_event_sets_organizer(self):
        self.client.force_authenticate(self.organizer)
        start = timezone.now() + timedelta(days=1)
        response = self.client.post("/api/events/", {
            "title": "Paid workshop",
            "location": "Yaounde",
            "start_date": start.isoformat(),
            "end_date": (start + timedelta(hours=2)).isoformat(),
            "capacity": 10,
            "price": "5000.00",
        })
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["organizer"], self.organizer.id)

    def test_negative_price_rejected(self):
        self.client.force_authenticate(self.organizer)
        start = timezone.now() + timedelta(days=1)
        response = self.client.post("/api/events/", {
            "title": "Bad",
            "location": "X",
            "start_date": start.isoformat(),
            "end_date": (start + timedelta(hours=2)).isoformat(),
            "capacity": 10,
            "price": "-1",
        })
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_only_organizer_can_edit(self):
        other = User.objects.create_user("other", password="pass12345")
        self.client.force_authenticate(other)
        response = self.client.patch(f"/api/events/{self.event.id}/", {"title": "Hack"})
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
