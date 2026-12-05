from django.contrib.auth import get_user_model
from django.db.models import Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from events.models import Event
from users.permissions import IsParticipant

from .models import MentorAssignment, Registration, Ticket
from .qr import make_qr_png, make_ticket_token
from .serializers import (
    AddParticipantSerializer,
    MentorAssignmentSerializer,
    RegisterInputSerializer,
    RegistrationSerializer,
    TicketSerializer,
)
from .services import RegistrationError, assign_mentors, register_user

User = get_user_model()


def error_response(error):
    return Response(
        {"detail": error.message, "code": error.code},
        status=status.HTTP_400_BAD_REQUEST,
    )


class RegisterToEventView(APIView):
    """POST /api/events/<id>/register/ - a participant registers themselves."""

    permission_classes = [permissions.IsAuthenticated, IsParticipant]

    @extend_schema(request=RegisterInputSerializer, responses={201: OpenApiTypes.OBJECT})
    def post(self, request, event_id):
        event = get_object_or_404(Event, pk=event_id)
        data = RegisterInputSerializer(data=request.data)
        data.is_valid(raise_exception=True)

        try:
            registration = register_user(
                event,
                request.user,
                payment_reference=data.validated_data.get("payment_reference", ""),
            )
        except RegistrationError as error:
            return error_response(error)

        return Response(
            {
                "registration": RegistrationSerializer(registration).data,
                "ticket": TicketSerializer(
                    registration.ticket, context={"request": request}
                ).data,
            },
            status=status.HTTP_201_CREATED,
        )


class EventRegistrationsView(APIView):
    """GET / POST /api/events/<id>/registrations/ - event organizer only.

    GET lists the registrations. POST adds a user (e.g. a mentor or a
    student for a mentorship event) without payment.
    """

    permission_classes = [permissions.IsAuthenticated]

    def get_event(self, request, event_id):
        event = get_object_or_404(Event, pk=event_id)
        if event.organizer_id != request.user.id:
            self.permission_denied(request, "Only the event organizer can do this.")
        return event

    @extend_schema(responses=RegistrationSerializer(many=True))
    def get(self, request, event_id):
        event = self.get_event(request, event_id)
        registrations = event.registrations.select_related("user", "ticket")
        return Response(RegistrationSerializer(registrations, many=True).data)

    @extend_schema(request=AddParticipantSerializer, responses={201: RegistrationSerializer})
    def post(self, request, event_id):
        event = self.get_event(request, event_id)
        data = AddParticipantSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        user = get_object_or_404(User, username=data.validated_data["username"])

        try:
            registration = register_user(
                event,
                user,
                is_mentor=data.validated_data["is_mentor"],
                added_by_organizer=True,
            )
        except RegistrationError as error:
            return error_response(error)

        return Response(
            RegistrationSerializer(registration).data, status=status.HTTP_201_CREATED
        )


class MyTicketsView(APIView):
    """GET /api/my-tickets/ - tickets of my confirmed registrations."""

    permission_classes = [permissions.IsAuthenticated]

    @extend_schema(responses=TicketSerializer(many=True))
    def get(self, request):
        tickets = Ticket.objects.filter(
            registration__user=request.user,
            registration__status=Registration.Status.CONFIRMED,
        ).select_related("registration__event")
        serializer = TicketSerializer(tickets, many=True, context={"request": request})
        return Response(serializer.data)


class CancelRegistrationView(APIView):
    """POST /api/registrations/<id>/cancel/ - cancel my own registration."""

    permission_classes = [permissions.IsAuthenticated]

    @extend_schema(request=None, responses=RegistrationSerializer)
    def post(self, request, pk):
        registration = get_object_or_404(Registration, pk=pk, user=request.user)

        if registration.status == Registration.Status.CANCELLED:
            return Response(
                {"detail": "Registration already cancelled."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        ticket = getattr(registration, "ticket", None)
        if ticket and ticket.is_checked_in:
            return Response(
                {"detail": "Cannot cancel after check-in."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        registration.status = Registration.Status.CANCELLED
        registration.save(update_fields=["status"])
        return Response(RegistrationSerializer(registration).data)


class TicketQRCodeView(APIView):
    """GET /api/tickets/<ticket_code>/qr/ - PNG QR code (ticket owner only)."""

    permission_classes = [permissions.IsAuthenticated]

    @extend_schema(responses={(200, "image/png"): OpenApiTypes.BINARY})
    def get(self, request, ticket_code):
        ticket = get_object_or_404(
            Ticket, ticket_code=ticket_code, registration__user=request.user
        )
        png = make_qr_png(make_ticket_token(ticket))
        return HttpResponse(png, content_type="image/png")


class AssignMentorsView(APIView):
    """POST /api/events/<id>/assign-mentors/ - event organizer only."""

    permission_classes = [permissions.IsAuthenticated]

    @extend_schema(request=None, responses=MentorAssignmentSerializer(many=True))
    def post(self, request, event_id):
        event = get_object_or_404(Event, pk=event_id)
        if event.organizer_id != request.user.id:
            self.permission_denied(request, "Only the event organizer can do this.")

        try:
            assignments = assign_mentors(event)
        except RegistrationError as error:
            return error_response(error)

        return Response(MentorAssignmentSerializer(assignments, many=True).data)


class MentorAssignmentsView(APIView):
    """GET /api/events/<id>/mentor-assignments/

    The organizer sees every pair; a participant only sees the pairs
    they are part of (their mentor, or their students).
    """

    permission_classes = [permissions.IsAuthenticated]

    @extend_schema(responses=MentorAssignmentSerializer(many=True))
    def get(self, request, event_id):
        event = get_object_or_404(Event, pk=event_id)
        assignments = MentorAssignment.objects.filter(event=event).select_related(
            "mentor", "student"
        )
        if event.organizer_id != request.user.id:
            assignments = assignments.filter(
                Q(mentor=request.user) | Q(student=request.user)
            )
        return Response(MentorAssignmentSerializer(assignments, many=True).data)
