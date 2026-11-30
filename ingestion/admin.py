from django.contrib import admin
from .models import WebhookEvent

@admin.register(WebhookEvent)
class WebhookEventAdmin(admin.ModelAdmin):
    list_display = ('id', 'source', 'event_type', 'status', 'retry_count', 'created_at')
    list_filter = ('status', 'source')
    search_fields = ('idempotency_key', 'event_type')
