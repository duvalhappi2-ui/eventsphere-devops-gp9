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
        "status",
    )

    list_filter = ("status", "start_date")

    search_fields = ("title", "location", "description")

    ordering = ("-created_at",)
