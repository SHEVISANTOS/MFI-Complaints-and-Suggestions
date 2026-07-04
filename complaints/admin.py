from django.contrib import admin
from .models import Ticket


@admin.register(Ticket)
class TicketAdmin(admin.ModelAdmin):
    list_display = (
        "id", "customer_name", "phone_number", "category", "department",
        "priority", "status", "is_ai_reviewed", "created_at",
    )
    list_filter = ("status", "category", "department", "priority", "is_ai_reviewed")
    search_fields = ("customer_name", "phone_number", "message_text")
    readonly_fields = ("created_at", "updated_at", "ai_response_time_ms", "ai_raw_error")
