from django.contrib import admin

from .models import Registration, Ticket


@admin.register(Registration)
class RegistrationAdmin(admin.ModelAdmin):
    list_display = ("user", "event", "status", "is_mentor", "amount_paid", "registered_at")
    list_filter = ("status", "is_mentor")
    search_fields = ("user__username", "event__title", "payment_reference")


@admin.register(Ticket)
class TicketAdmin(admin.ModelAdmin):
    list_display = ("ticket_code", "registration", "is_checked_in", "checked_in_at")
    list_filter = ("is_checked_in",)
    readonly_fields = ("ticket_code",)
