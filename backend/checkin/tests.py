from django.core import signing
from rest_framework import status
from rest_framework.test import APITestCase

from registrations.models import Ticket
from registrations.qr import SALT, make_ticket_token
from registrations.services import register_user
from registrations.testing import make_event, make_user


class ScanTests(APITestCase):
    def setUp(self):
        self.organizer = make_user("org", role="organizer")
        self.alice = make_user("alice")
        self.event = make_event(self.organizer)
        self.registration = register_user(self.event, self.alice)
        self.ticket = self.registration.ticket
        self.token = make_ticket_token(self.ticket)
        self.client.force_authenticate(self.organizer)

    def scan(self, token=None, **extra):
        return self.client.post(
            "/api/checkin/scan/", {"token": token or self.token, **extra}
        )

    def test_valid_scan_checks_in(self):
        response = self.scan()
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["result"], "valid")
        self.assertEqual(response.data["attendee"], "alice")
        self.ticket.refresh_from_db()
        self.assertTrue(self.ticket.is_checked_in)
        self.assertIsNotNone(self.ticket.checked_in_at)

    def test_second_scan_is_already_checked_in(self):
        self.scan()
        response = self.scan()
        self.assertEqual(response.status_code, status.HTTP_409_CONFLICT)
        self.assertEqual(response.data["result"], "already_checked_in")
        self.assertIsNotNone(response.data["checked_in_at"])

    def test_tampered_token_is_invalid(self):
        response = self.scan(self.token[:-3] + "abc")
        self.assertEqual(response.data["result"], "invalid")

    def test_raw_ticket_code_is_invalid(self):
        response = self.scan(str(self.ticket.ticket_code))
        self.assertEqual(response.data["result"], "invalid")

    def test_unknown_ticket_is_invalid(self):
        token = signing.dumps(
            {"ticket_code": "00000000-0000-0000-0000-000000000000"}, salt=SALT
        )
        self.assertEqual(self.scan(token).data["result"], "invalid")

    def test_cancelled_registration_is_invalid(self):
        self.registration.status = "cancelled"
        self.registration.save()
        self.assertEqual(self.scan().data["result"], "invalid")
        self.ticket.refresh_from_db()
        self.assertFalse(self.ticket.is_checked_in)

    def test_other_organizer_gets_wrong_event(self):
        self.client.force_authenticate(make_user("org2", role="organizer"))
        response = self.scan()
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(response.data["result"], "wrong_event")

    def test_event_id_mismatch_gets_wrong_event(self):
        other_event = make_event(self.organizer, title="Other")
        self.assertEqual(self.scan(event_id=other_event.id).data["result"], "wrong_event")
        self.assertEqual(self.scan(event_id=self.event.id).data["result"], "valid")

    def test_participant_cannot_scan(self):
        self.client.force_authenticate(self.alice)
        self.assertEqual(self.scan().status_code, status.HTTP_403_FORBIDDEN)

    def test_missing_token(self):
        response = self.client.post("/api/checkin/scan/", {})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)


class AttendanceTests(APITestCase):
    def setUp(self):
        self.organizer = make_user("org", role="organizer")
        self.event = make_event(self.organizer)
        for name in ["alice", "bob", "carol", "dave"]:
            register_user(self.event, make_user(name))
        # dave cancels, alice is checked in.
        self.event.registrations.filter(user__username="dave").update(status="cancelled")
        Ticket.objects.filter(registration__user__username="alice").update(
            is_checked_in=True
        )
        self.url = f"/api/events/{self.event.id}/attendance/"

    def test_attendance_totals(self):
        self.client.force_authenticate(self.organizer)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["registered"], 3)
        self.assertEqual(response.data["checked_in"], 1)
        self.assertEqual(response.data["attendance_rate"], 33.3)
        names = [a["username"] for a in response.data["attendees"]]
        self.assertEqual(names, ["alice", "bob", "carol"])

    def test_empty_event_rate_is_zero(self):
        empty = make_event(self.organizer, title="Empty")
        self.client.force_authenticate(self.organizer)
        response = self.client.get(f"/api/events/{empty.id}/attendance/")
        self.assertEqual(response.data["attendance_rate"], 0)

    def test_only_organizer(self):
        self.client.force_authenticate(make_user("alice2"))
        self.assertEqual(self.client.get(self.url).status_code, 403)
