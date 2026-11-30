from django.db import IntegrityError
from rest_framework import status
from rest_framework.views import APIView
from rest_framework.response import Response
from .models import WebhookEvent
from .security import verify_hmac_signature
from .serializers import WebhookIngestSerializer, WebhookEventDetailSerializer
from .tasks import process_webhook_event

class WebhookIngestView(APIView):
    def post(self, request):
        signature = request.headers.get('X-Hub-Signature-256', '')
        if not verify_hmac_signature(request.body, signature):
            return Response(
                {'error': 'Invalid or missing HMAC signature'},
                status=status.HTTP_401_UNAUTHORIZED
            )

        idempotency_key = request.headers.get('X-Idempotency-Key', '').strip()
        if not idempotency_key:
            return Response(
                {'error': 'X-Idempotency-Key header is required'},
                status=status.HTTP_400_BAD_REQUEST
            )

        existing_event = WebhookEvent.objects.filter(idempotency_key=idempotency_key).first()
        if existing_event:
            return Response(
                {
                    'message': 'Duplicate event ignored (Idempotent)',
                    'event_id': str(existing_event.id),
                    'status': existing_event.status
                },
                status=status.HTTP_200_OK
            )

        serializer = WebhookIngestSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        try:
            event = WebhookEvent.objects.create(
                idempotency_key=idempotency_key,
                source=serializer.validated_data['source'],
                event_type=serializer.validated_data['event_type'],
                raw_payload=request.data,
                status='PENDING'
            )
        except IntegrityError:
            existing = WebhookEvent.objects.get(idempotency_key=idempotency_key)
            return Response(
                {'message': 'Duplicate event ignored', 'event_id': str(existing.id)},
                status=status.HTTP_200_OK
            )

        process_webhook_event.delay(str(event.id))

        return Response(
            {
                'message': 'Webhook accepted for asynchronous ETL processing',
                'event_id': str(event.id),
                'status': event.status
            },
            status=status.HTTP_202_ACCEPTED
        )

class FailedDeliveryAuditView(APIView):
    def get(self, request):
        failed_events = WebhookEvent.objects.filter(status='FAILED')
        serializer = WebhookEventDetailSerializer(failed_events, many=True)
        return Response(
            {
                'failed_count': failed_events.count(),
                'failed_events': serializer.data
            },
            status=status.HTTP_200_OK
        )

class AllEventsAuditView(APIView):
    def get(self, request):
        events = WebhookEvent.objects.all()[:50]
        serializer = WebhookEventDetailSerializer(events, many=True)
        return Response({'total': events.count(), 'events': serializer.data})
