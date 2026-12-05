from django.core import signing
from django.core.exceptions import ValidationError
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import permissions, serializers, status
from rest_framework.response import Response
from rest_framework.views import APIView

from events.models import Event
from registrations.models import Registration, Ticket
from registrations.qr import read_ticket_token
from users.permissions import IsOrganizer


class ScanInputSerializer(serializers.Serializer):
    token = serializers.CharField()
    # Optional: the event being checked in at the door.
    event_id = serializers.IntegerField(required=False)


def result(name, message, http_status, ticket=None):
    data = {"result": name, "detail": message}
    if ticket is not None:
        registration = ticket.registration
        data["ticket_code"] = str(ticket.ticket_code)
        data["attendee"] = registration.user.username
        data["event_id"] = registration.event_id
        data["event_title"] = registration.event.title
        data["checked_in_at"] = ticket.checked_in_at
    return Response(data, status=http_status)


class ScanTicketView(APIView):
    """POST /api/checkin/scan/ {"token": "..."} - organizer scans a QR code.

    Results: valid | already_checked_in | invalid | wrong_event
    """

    permission_classes = [permissions.IsAuthenticated, IsOrganizer]

    @extend_schema(request=ScanInputSerializer, responses=OpenApiTypes.OBJECT)
    def post(self, request):
        data = ScanInputSerializer(data=request.data)
        data.is_valid(raise_exception=True)

        # 1. Check the signature.
        try:
            ticket_code = read_ticket_token(data.validated_data["token"])
        except (signing.BadSignature, KeyError, TypeError):
            return result("invalid", "Invalid QR code.", status.HTTP_400_BAD_REQUEST)

        # The transaction + select_for_update locks the ticket row, so two
        # scanners cannot check in the same ticket at the same time.
        with transaction.atomic():
            # 2. Check the ticket exists.
            try:
                ticket = (
                    Ticket.objects.select_for_update(of=("self",))
                    .select_related("registration__event", "registration__user")
                    .get(ticket_code=ticket_code)
                )
            except (Ticket.DoesNotExist, ValidationError):
                return result("invalid", "Ticket not found.", status.HTTP_400_BAD_REQUEST)

            # 3. Check the event belongs to this organizer (and is the one
            #    being scanned, if event_id was given).
            event = ticket.registration.event
            wanted_event = data.validated_data.get("event_id")
            if event.organizer_id != request.user.id or (
                wanted_event is not None and wanted_event != event.id
            ):
                return result(
                    "wrong_event",
                    "This ticket is for another event.",
                    status.HTTP_403_FORBIDDEN,
                )

            # 4. Check the registration is confirmed (not cancelled).
            if ticket.registration.status != Registration.Status.CONFIRMED:
                return result(
                    "invalid",
                    "Registration is not confirmed.",
                    status.HTTP_400_BAD_REQUEST,
                    ticket,
                )

            # 5. Check it was not already used.
            if ticket.is_checked_in:
                return result(
                    "already_checked_in",
                    "Ticket already checked in.",
                    status.HTTP_409_CONFLICT,
                    ticket,
                )

            ticket.is_checked_in = True
            ticket.checked_in_at = timezone.now()
            ticket.save(update_fields=["is_checked_in", "checked_in_at"])

        return result("valid", "Check-in successful.", status.HTTP_200_OK, ticket)


class AttendanceView(APIView):
    """GET /api/events/<id>/attendance/ - totals and attendee list (organizer)."""

    permission_classes = [permissions.IsAuthenticated]

    @extend_schema(responses=OpenApiTypes.OBJECT)
    def get(self, request, event_id):
        event = get_object_or_404(Event, pk=event_id)
        if event.organizer_id != request.user.id:
            self.permission_denied(request, "Only the event organizer can do this.")

        registrations = (
            event.registrations.filter(status=Registration.Status.CONFIRMED)
            .select_related("user", "ticket")
            .order_by("user__username")
        )

        attendees = []
        for registration in registrations:
            ticket = registration.ticket
            attendees.append({
                "username": registration.user.username,
                "full_name": registration.user.get_full_name(),
                "is_mentor": registration.is_mentor,
                "ticket_code": str(ticket.ticket_code),
                "is_checked_in": ticket.is_checked_in,
                "checked_in_at": ticket.checked_in_at,
            })

        registered = len(attendees)
        checked_in = sum(1 for a in attendees if a["is_checked_in"])
        rate = round(checked_in * 100 / registered, 1) if registered else 0

        return Response({
            "event_id": event.id,
            "event_title": event.title,
            "registered": registered,
            "checked_in": checked_in,
            "attendance_rate": rate,
            "attendees": attendees,
        })
