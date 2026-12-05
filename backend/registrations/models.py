import uuid

from django.conf import settings
from django.db import models

from events.models import Event


class Registration(models.Model):
    """A user's place in an event."""

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        CONFIRMED = "confirmed", "Confirmed"
        CANCELLED = "cancelled", "Cancelled"

    event = models.ForeignKey(
        Event, on_delete=models.CASCADE, related_name="registrations"
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="registrations",
    )
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.PENDING
    )
    registered_at = models.DateTimeField(auto_now_add=True)
    # Only used for mentorship events: True = mentor, False = student.
    is_mentor = models.BooleanField(default=False)

    # Simulated payment (no real payment provider).
    payment_reference = models.CharField(max_length=100, blank=True)
    amount_paid = models.DecimalField(max_digits=10, decimal_places=2, default=0)

    class Meta:
        ordering = ["-registered_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["event", "user"], name="unique_registration_per_event"
            )
        ]

    def __str__(self):
        return f"{self.user} -> {self.event} ({self.status})"


class Ticket(models.Model):
    """The ticket issued when a registration is confirmed."""

    registration = models.OneToOneField(
        Registration, on_delete=models.CASCADE, related_name="ticket"
    )
    ticket_code = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    issued_at = models.DateTimeField(auto_now_add=True)
    is_checked_in = models.BooleanField(default=False)
    checked_in_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return str(self.ticket_code)
