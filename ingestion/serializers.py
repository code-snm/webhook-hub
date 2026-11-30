from rest_framework import serializers
from .models import WebhookEvent

class WebhookIngestSerializer(serializers.Serializer):
    source = serializers.CharField(max_length=100)
    event_type = serializers.CharField(max_length=100)
    data = serializers.DictField()

class WebhookEventDetailSerializer(serializers.ModelSerializer):
    class Meta:
        model = WebhookEvent
        fields = [
            'id', 'idempotency_key', 'source', 'event_type',
            'raw_payload', 'transformed_data', 'status',
            'retry_count', 'error_message', 'created_at', 'processed_at'
        ]
