"""Business rules for registering a user to an event.

Kept outside the views so the same rules are used when a participant
registers themselves and when an organizer adds someone.
"""
from django.db import transaction

from events.models import Event

from .models import MentorAssignment, Registration, Ticket


class RegistrationError(Exception):
    def __init__(self, message, code):
        super().__init__(message)
        self.message = message
        self.code = code


def register_user(event, user, payment_reference="", is_mentor=False,
                  added_by_organizer=False):
    """Create (or re-activate) a confirmed registration and its ticket."""
    with transaction.atomic():
        # Lock the event row so two people cannot take the last seat at once.
        event = Event.objects.select_for_update().get(pk=event.pk)

        if event.organizer_id == user.id:
            raise RegistrationError(
                "The organizer cannot register to their own event.", "organizer"
            )

        if not added_by_organizer and event.status != Event.Status.PUBLISHED:
            raise RegistrationError("This event is not open.", "not_published")

        existing = Registration.objects.filter(event=event, user=user).first()
        if existing and existing.status != Registration.Status.CANCELLED:
            raise RegistrationError(
                "Already registered to this event.", "already_registered"
            )

        confirmed = Registration.objects.filter(
            event=event, status=Registration.Status.CONFIRMED
        ).count()
        if confirmed >= event.capacity:
            raise RegistrationError("This event is full.", "event_full")

        # Simulated payment: a paid event just needs a payment reference.
        amount_paid = 0
        if event.price > 0 and not added_by_organizer:
            if not payment_reference:
                raise RegistrationError(
                    "This event is paid: payment_reference is required.",
                    "payment_required",
                )
            amount_paid = event.price

        # A cancelled registration is re-used (unique event/user constraint).
        registration = existing or Registration(event=event, user=user)
        registration.status = Registration.Status.CONFIRMED
        registration.is_mentor = is_mentor
        registration.payment_reference = payment_reference
        registration.amount_paid = amount_paid
        registration.save()

        Ticket.objects.get_or_create(registration=registration)
        return registration


def assign_mentors(event):
    """Distribute the event's students across its mentors (round-robin).

    Mentors  = confirmed registrations with is_mentor=True
    Students = the other confirmed registrations
    Previous assignments of the event are replaced.
    """
    if event.event_type != Event.EventType.MENTORSHIP:
        raise RegistrationError(
            "Mentors can only be assigned on mentorship events.", "not_mentorship"
        )

    confirmed = event.registrations.filter(
        status=Registration.Status.CONFIRMED
    ).order_by("registered_at", "id")
    mentors = [r.user for r in confirmed if r.is_mentor]
    students = [r.user for r in confirmed if not r.is_mentor]

    if not mentors:
        raise RegistrationError("This event has no mentors.", "no_mentors")

    with transaction.atomic():
        MentorAssignment.objects.filter(event=event).delete()
        assignments = [
            MentorAssignment(
                event=event,
                # student 0 -> mentor 0, student 1 -> mentor 1, ... then wrap.
                mentor=mentors[index % len(mentors)],
                student=student,
            )
            for index, student in enumerate(students)
        ]
        MentorAssignment.objects.bulk_create(assignments)

    return MentorAssignment.objects.filter(event=event).select_related(
        "mentor", "student"
    )
