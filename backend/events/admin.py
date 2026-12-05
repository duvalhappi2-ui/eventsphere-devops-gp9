from django.contrib import admin
from .models import Event


@admin.register(Event)
class EventAdmin(admin.ModelAdmin):

    list_display = (
        "title",
        "organizer",
        "location",
        "start_date",
        "end_date",
        "capacity",
        "price",
        "event_type",
        "status",
    )

    list_filter = ("status", "event_type", "start_date")

    search_fields = ("title", "location")

    ordering = ("-created_at",)
