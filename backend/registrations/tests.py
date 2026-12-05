from django.core import signing
from rest_framework import status
from rest_framework.test import APITestCase

from events.models import Event

from .models import MentorAssignment, Registration, Ticket
from .qr import make_ticket_token, read_ticket_token
from .services import register_user
from .testing import make_event, make_user


class RegisterTests(APITestCase):
    def setUp(self):
        self.organizer = make_user("org", role="organizer")
        self.alice = make_user("alice")
        self.event = make_event(self.organizer)
        self.client.force_authenticate(self.alice)

    def register(self, event=None, **data):
        event = event or self.event
        return self.client.post(f"/api/events/{event.id}/register/", data)

    def test_free_event_creates_confirmed_registration_and_ticket(self):
        response = self.register()
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        registration = Registration.objects.get(user=self.alice)
        self.assertEqual(registration.status, "confirmed")
        self.assertEqual(registration.amount_paid, 0)
        self.assertTrue(Ticket.objects.filter(registration=registration).exists())
        self.assertEqual(
            response.data["ticket"]["ticket_code"], str(registration.ticket.ticket_code)
        )

    def test_paid_event_requires_payment_reference(self):
        paid = make_event(self.organizer, price=5000)
        response = self.register(paid)
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data["code"], "payment_required")

        response = self.register(paid, payment_reference="SIM-123")
        self.assertEqual(response.status_code, 201)
        registration = Registration.objects.get(event=paid)
        self.assertEqual(registration.amount_paid, 5000)
        self.assertEqual(registration.payment_reference, "SIM-123")

    def test_unpublished_event_rejected(self):
        draft = make_event(self.organizer, status=Event.Status.DRAFT)
        self.assertEqual(self.register(draft).data["code"], "not_published")

    def test_full_event_rejected(self):
        small = make_event(self.organizer, capacity=1)
        self.assertEqual(self.register(small).status_code, 201)
        self.client.force_authenticate(make_user("bob"))
        self.assertEqual(self.register(small).data["code"], "event_full")

    def test_cannot_register_twice(self):
        self.register()
        self.assertEqual(self.register().data["code"], "already_registered")

    def test_organizer_role_cannot_self_register(self):
        self.client.force_authenticate(self.organizer)
        self.assertEqual(self.register().status_code, status.HTTP_403_FORBIDDEN)

    def test_requires_authentication(self):
        self.client.force_authenticate(None)
        self.assertEqual(self.register().status_code, 401)

    def test_unknown_event_404(self):
        response = self.client.post("/api/events/9999/register/")
        self.assertEqual(response.status_code, 404)


class MyTicketsAndCancelTests(APITestCase):
    def setUp(self):
        self.organizer = make_user("org", role="organizer")
        self.alice = make_user("alice")
        self.event = make_event(self.organizer, capacity=1)
        self.client.force_authenticate(self.alice)
        self.client.post(f"/api/events/{self.event.id}/register/")
        self.registration = Registration.objects.get(user=self.alice)

    def test_my_tickets(self):
        response = self.client.get("/api/my-tickets/")
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]["event_title"], "DevOps Meetup")

        self.client.force_authenticate(make_user("bob"))
        self.assertEqual(self.client.get("/api/my-tickets/").data, [])

    def test_cancel_frees_the_seat_and_hides_ticket(self):
        url = f"/api/registrations/{self.registration.id}/cancel/"
        response = self.client.post(url)
        self.assertEqual(response.data["status"], "cancelled")
        self.assertEqual(self.client.get("/api/my-tickets/").data, [])
        self.assertEqual(self.client.post(url).status_code, 400)

        # The seat is free again for someone else.
        self.client.force_authenticate(make_user("bob"))
        response = self.client.post(f"/api/events/{self.event.id}/register/")
        self.assertEqual(response.status_code, 201)

    def test_can_register_again_after_cancel(self):
        self.client.post(f"/api/registrations/{self.registration.id}/cancel/")
        response = self.client.post(f"/api/events/{self.event.id}/register/")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(Registration.objects.filter(user=self.alice).count(), 1)

    def test_cannot_cancel_someone_elses_registration(self):
        self.client.force_authenticate(make_user("bob"))
        url = f"/api/registrations/{self.registration.id}/cancel/"
        self.assertEqual(self.client.post(url).status_code, 404)

    def test_cannot_cancel_after_check_in(self):
        ticket = self.registration.ticket
        ticket.is_checked_in = True
        ticket.save()
        url = f"/api/registrations/{self.registration.id}/cancel/"
        self.assertEqual(self.client.post(url).status_code, 400)


class OrganizerRegistrationsTests(APITestCase):
    def setUp(self):
        self.organizer = make_user("org", role="organizer")
        self.event = make_event(self.organizer, price=1000)
        self.url = f"/api/events/{self.event.id}/registrations/"

    def test_organizer_sees_registrations(self):
        alice = make_user("alice")
        self.client.force_authenticate(alice)
        self.client.post(
            f"/api/events/{self.event.id}/register/", {"payment_reference": "SIM-1"}
        )
        self.client.force_authenticate(self.organizer)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data[0]["username"], "alice")

    def test_other_users_forbidden(self):
        self.client.force_authenticate(make_user("other", role="organizer"))
        self.assertEqual(self.client.get(self.url).status_code, 403)

    def test_organizer_adds_mentor_without_payment(self):
        make_user("mentor1")
        self.client.force_authenticate(self.organizer)
        response = self.client.post(self.url, {"username": "mentor1", "is_mentor": True})
        self.assertEqual(response.status_code, 201)
        self.assertTrue(response.data["is_mentor"])
        self.assertEqual(response.data["status"], "confirmed")

    def test_add_unknown_user_404(self):
        self.client.force_authenticate(self.organizer)
        self.assertEqual(self.client.post(self.url, {"username": "ghost"}).status_code, 404)


class QRCodeTests(APITestCase):
    def setUp(self):
        self.organizer = make_user("org", role="organizer")
        self.alice = make_user("alice")
        self.event = make_event(self.organizer)
        self.client.force_authenticate(self.alice)
        self.client.post(f"/api/events/{self.event.id}/register/")
        self.ticket = Ticket.objects.get(registration__user=self.alice)
        self.url = f"/api/tickets/{self.ticket.ticket_code}/qr/"

    def test_token_round_trip(self):
        token = make_ticket_token(self.ticket)
        # The token is signed: it is not just the raw ticket code.
        self.assertNotEqual(token, str(self.ticket.ticket_code))
        self.assertIn(":", token)
        self.assertEqual(read_ticket_token(token), str(self.ticket.ticket_code))

    def test_tampered_token_rejected(self):
        token = make_ticket_token(self.ticket)
        with self.assertRaises(signing.BadSignature):
            read_ticket_token(token[:-2] + "xx")

    def test_owner_gets_png(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "image/png")
        self.assertTrue(response.content.startswith(b"\x89PNG"))

    def test_other_user_cannot_get_qr(self):
        self.client.force_authenticate(make_user("bob"))
        self.assertEqual(self.client.get(self.url).status_code, 404)

    def test_ticket_serializer_has_qr_url(self):
        tickets = self.client.get("/api/my-tickets/").data
        self.assertTrue(tickets[0]["qr_url"].endswith(self.url))
        self.assertTrue(tickets[0]["qr_url"].startswith("http"))


class MentorshipTests(APITestCase):
    def setUp(self):
        self.organizer = make_user("org", role="organizer")
        self.event = make_event(self.organizer, event_type="mentorship")
        self.mentors = [make_user(f"mentor{i}") for i in range(2)]
        self.students = [make_user(f"student{i}") for i in range(5)]
        for mentor in self.mentors:
            register_user(self.event, mentor, is_mentor=True, added_by_organizer=True)
        for student in self.students:
            register_user(self.event, student, added_by_organizer=True)
        self.assign_url = f"/api/events/{self.event.id}/assign-mentors/"
        self.list_url = f"/api/events/{self.event.id}/mentor-assignments/"

    def test_round_robin_distribution(self):
        self.client.force_authenticate(self.organizer)
        response = self.client.post(self.assign_url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 5)
        counts = {
            m.username: MentorAssignment.objects.filter(mentor=m).count()
            for m in self.mentors
        }
        self.assertEqual(counts, {"mentor0": 3, "mentor1": 2})
        pair = MentorAssignment.objects.get(student=self.students[1])
        self.assertEqual(pair.mentor, self.mentors[1])

    def test_reassign_replaces_previous_and_skips_cancelled(self):
        self.client.force_authenticate(self.organizer)
        self.client.post(self.assign_url)
        Registration.objects.filter(user=self.students[0]).update(status="cancelled")
        self.client.post(self.assign_url)
        self.assertEqual(MentorAssignment.objects.filter(event=self.event).count(), 4)
        self.assertFalse(MentorAssignment.objects.filter(student=self.students[0]).exists())

    def test_no_mentors(self):
        event = make_event(self.organizer, event_type="mentorship", title="Empty")
        self.client.force_authenticate(self.organizer)
        response = self.client.post(f"/api/events/{event.id}/assign-mentors/")
        self.assertEqual(response.data["code"], "no_mentors")

    def test_only_mentorship_events(self):
        event = make_event(self.organizer, title="Standard")
        self.client.force_authenticate(self.organizer)
        response = self.client.post(f"/api/events/{event.id}/assign-mentors/")
        self.assertEqual(response.data["code"], "not_mentorship")

    def test_only_organizer_can_assign(self):
        self.client.force_authenticate(self.mentors[0])
        self.assertEqual(self.client.post(self.assign_url).status_code, 403)

    def test_list_visibility(self):
        self.client.force_authenticate(self.organizer)
        self.client.post(self.assign_url)
        self.assertEqual(len(self.client.get(self.list_url).data), 5)

        self.client.force_authenticate(self.mentors[1])
        self.assertEqual(len(self.client.get(self.list_url).data), 2)

        self.client.force_authenticate(self.students[0])
        data = self.client.get(self.list_url).data
        self.assertEqual(len(data), 1)
        self.assertEqual(data[0]["mentor_username"], "mentor0")

        self.client.force_authenticate(make_user("stranger"))
        self.assertEqual(self.client.get(self.list_url).data, [])
