from django.urls import path

from .views import AttendanceView, ScanTicketView

urlpatterns = [
    path("checkin/scan/", ScanTicketView.as_view(), name="checkin-scan"),
    path("events/<int:event_id>/attendance/", AttendanceView.as_view(),
         name="event-attendance"),
]
