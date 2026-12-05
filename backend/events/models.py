from django.db import models
from django.conf import settings
from django.core.exceptions import ValidationError


class Event(models.Model):

    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        PUBLISHED = "published", "Published"
        CANCELLED = "cancelled", "Cancelled"
        COMPLETED = "completed", "Completed"

    title = models.CharField(max_length=255)

    image = models.ImageField(upload_to="events/", blank=True, null=True)

    location = models.CharField(max_length=255)

    start_date = models.DateTimeField()

    end_date = models.DateTimeField()

    capacity = models.PositiveIntegerField()

    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.DRAFT
    )

    organizer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="organized_events",
    )

    created_at = models.DateTimeField(auto_now_add=True)

    updated_at = models.DateTimeField(auto_now=True)

    def clean(self):
        if self.end_date and self.start_date:
            if self.end_date <= self.start_date:
                raise ValidationError(
                    "The event end date must be after the start date."
                )

        if self.capacity is not None and self.capacity <= 0:
            raise ValidationError("Event capacity must be greater than zero.")

    def __str__(self):
        return self.title

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Event"
        verbose_name_plural = "Events"
