from django.urls import reverse
from rest_framework import serializers

from .models import MentorAssignment, Registration, Ticket


class TicketSerializer(serializers.ModelSerializer):
    registration_id = serializers.IntegerField(source="registration.id", read_only=True)
    status = serializers.CharField(source="registration.status", read_only=True)
    event_id = serializers.IntegerField(source="registration.event.id", read_only=True)
    event_title = serializers.CharField(source="registration.event.title", read_only=True)
    event_location = serializers.CharField(
        source="registration.event.location", read_only=True
    )
    event_start = serializers.DateTimeField(
        source="registration.event.start_date", read_only=True
    )
    qr_url = serializers.SerializerMethodField()

    class Meta:
        model = Ticket
        fields = [
            "ticket_code", "qr_url", "issued_at", "is_checked_in", "checked_in_at",
            "registration_id", "status",
            "event_id", "event_title", "event_location", "event_start",
        ]

    def get_qr_url(self, ticket) -> str:
        url = reverse("ticket-qr", args=[ticket.ticket_code])
        request = self.context.get("request")
        return request.build_absolute_uri(url) if request else url


class RegistrationSerializer(serializers.ModelSerializer):
    username = serializers.CharField(source="user.username", read_only=True)
    event_title = serializers.CharField(source="event.title", read_only=True)
    ticket_code = serializers.UUIDField(source="ticket.ticket_code", read_only=True)

    class Meta:
        model = Registration
        fields = [
            "id", "event", "event_title", "user", "username", "status",
            "is_mentor", "registered_at", "payment_reference", "amount_paid",
            "ticket_code",
        ]
        read_only_fields = fields


class RegisterInputSerializer(serializers.Serializer):
    """Body of POST /api/events/<id>/register/."""

    payment_reference = serializers.CharField(
        required=False, allow_blank=True, max_length=100
    )


class AddParticipantSerializer(serializers.Serializer):
    """Body of POST /api/events/<id>/registrations/ (organizer adds someone)."""

    username = serializers.CharField()
    is_mentor = serializers.BooleanField(default=False)


class MentorAssignmentSerializer(serializers.ModelSerializer):
    mentor_username = serializers.CharField(source="mentor.username", read_only=True)
    student_username = serializers.CharField(source="student.username", read_only=True)

    class Meta:
        model = MentorAssignment
        fields = [
            "id", "event", "mentor", "mentor_username",
            "student", "student_username", "assigned_at",
        ]
        read_only_fields = fields
