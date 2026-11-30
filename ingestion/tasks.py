from celery import shared_task
from django.utils import timezone
from .models import WebhookEvent

@shared_task(bind=True, max_retries=3)
def process_webhook_event(self, event_id: str):
    try:
        event = WebhookEvent.objects.get(id=event_id)
        event.status = 'PROCESSING'
        event.save(update_fields=['status'])

        data = event.raw_payload.get('data', {})
        if data.get('force_fail') is True:
            raise ValueError("Simulated downstream transformation error")

        transformed = {
            'normalized_source': event.source.strip().lower(),
            'normalized_event': event.event_type.strip().upper(),
            'record_id': data.get('id', 'N/A'),
            'amount_inr': float(data.get('amount', 0)),
            'customer_email': str(data.get('email', '')).lower(),
            'etl_ingested_timestamp': timezone.now().isoformat(),
        }

        event.transformed_data = transformed
        event.status = 'PROCESSED'
        event.processed_at = timezone.now()
        event.error_message = None
        event.save(update_fields=['transformed_data', 'status', 'processed_at', 'error_message'])
        return f"Processed event {event_id}"

    except Exception as exc:
        event = WebhookEvent.objects.filter(id=event_id).first()
        if event:
            event.retry_count += 1
            event.error_message = str(exc)
            if self.request.retries >= self.max_retries:
                event.status = 'FAILED'
                event.save(update_fields=['retry_count', 'error_message', 'status'])
                return f"Failed permanently: {event_id}"
            event.save(update_fields=['retry_count', 'error_message'])

        backoff_seconds = 2 ** (self.request.retries + 1)
        raise self.retry(exc=exc, countdown=backoff_seconds)
