from django.urls import path

from .views import (
    AssignMentorsView,
    CancelRegistrationView,
    EventRegistrationsView,
    MentorAssignmentsView,
    MyTicketsView,
    RegisterToEventView,
    TicketQRCodeView,
)

urlpatterns = [
    path("events/<int:event_id>/register/", RegisterToEventView.as_view(),
         name="event-register"),
    path("events/<int:event_id>/registrations/", EventRegistrationsView.as_view(),
         name="event-registrations"),
    path("my-tickets/", MyTicketsView.as_view(), name="my-tickets"),
    path("registrations/<int:pk>/cancel/", CancelRegistrationView.as_view(),
         name="registration-cancel"),
    path("tickets/<uuid:ticket_code>/qr/", TicketQRCodeView.as_view(),
         name="ticket-qr"),
    path("events/<int:event_id>/assign-mentors/", AssignMentorsView.as_view(),
         name="event-assign-mentors"),
    path("events/<int:event_id>/mentor-assignments/", MentorAssignmentsView.as_view(),
         name="event-mentor-assignments"),
]
