from django.urls import path

from .views import (
    CancelRegistrationView,
    EventRegistrationsView,
    MyTicketsView,
    RegisterToEventView,
)

urlpatterns = [
    path("events/<int:event_id>/register/", RegisterToEventView.as_view(),
         name="event-register"),
    path("events/<int:event_id>/registrations/", EventRegistrationsView.as_view(),
         name="event-registrations"),
    path("my-tickets/", MyTicketsView.as_view(), name="my-tickets"),
    path("registrations/<int:pk>/cancel/", CancelRegistrationView.as_view(),
         name="registration-cancel"),
]
