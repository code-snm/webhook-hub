import json
from unittest.mock import patch
from django.test import TestCase, override_settings
from django.urls import reverse
from rest_framework.test import APIClient
from .models import WebhookEvent
from .security import generate_hmac_signature
from .tasks import process_webhook_event

class WebhookHubTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.ingest_url = reverse('webhook-ingest')
        self.failed_url = reverse('webhook-failed-audit')
        self.payload = {
            'source': 'Razorpay',
            'event_type': 'payment.captured',
            'data': {'id': 'pay_101', 'amount': 5000, 'email': 'USER@Example.com'}
        }
        self.raw_body = json.dumps(self.payload).encode('utf-8')
        self.valid_sig = generate_hmac_signature(self.raw_body)

    @patch('ingestion.views.process_webhook_event.delay')
    def test_1_valid_webhook_returns_202(self, mock_delay):
        res = self.client.post(
            self.ingest_url, data=self.raw_body, content_type='application/json',
            HTTP_X_HUB_SIGNATURE_256=self.valid_sig,
            HTTP_X_IDEMPOTENCY_KEY='idem-key-001'
        )
        self.assertEqual(res.status_code, 202)
        self.assertEqual(WebhookEvent.objects.count(), 1)
        mock_delay.assert_called_once()

    def test_2_invalid_hmac_signature_returns_401(self):
        res = self.client.post(
            self.ingest_url, data=self.raw_body, content_type='application/json',
            HTTP_X_HUB_SIGNATURE_256='sha256=wrongsignature',
            HTTP_X_IDEMPOTENCY_KEY='idem-key-002'
        )
        self.assertEqual(res.status_code, 401)
        self.assertEqual(WebhookEvent.objects.count(), 0)

    def test_3_missing_idempotency_key_returns_400(self):
        res = self.client.post(
            self.ingest_url, data=self.raw_body, content_type='application/json',
            HTTP_X_HUB_SIGNATURE_256=self.valid_sig
        )
        self.assertEqual(res.status_code, 400)

    @patch('ingestion.views.process_webhook_event.delay')
    def test_4_duplicate_idempotency_key_deduplicated(self, mock_delay):
        self.client.post(
            self.ingest_url, data=self.raw_body, content_type='application/json',
            HTTP_X_HUB_SIGNATURE_256=self.valid_sig,
            HTTP_X_IDEMPOTENCY_KEY='idem-dup-001'
        )
        res2 = self.client.post(
            self.ingest_url, data=self.raw_body, content_type='application/json',
            HTTP_X_HUB_SIGNATURE_256=self.valid_sig,
            HTTP_X_IDEMPOTENCY_KEY='idem-dup-001'
        )
        self.assertEqual(res2.status_code, 200)
        self.assertEqual(WebhookEvent.objects.count(), 1)
        mock_delay.assert_called_once()

    @patch('ingestion.views.process_webhook_event.delay')
    def test_5_invalid_json_schema_returns_400(self, mock_delay):
        bad_payload = {'source': 'Stripe'}
        raw = json.dumps(bad_payload).encode('utf-8')
        sig = generate_hmac_signature(raw)
        res = self.client.post(
            self.ingest_url, data=raw, content_type='application/json',
            HTTP_X_HUB_SIGNATURE_256=sig,
            HTTP_X_IDEMPOTENCY_KEY='idem-bad-001'
        )
        self.assertEqual(res.status_code, 400)

    @override_settings(CELERY_TASK_ALWAYS_EAGER=True)
    def test_6_etl_transformation_succeeds(self):
        event = WebhookEvent.objects.create(
            idempotency_key='idem-etl-001',
            source='Razorpay',
            event_type='payment.captured',
            raw_payload=self.payload
        )
        process_webhook_event(str(event.id))
        event.refresh_from_db()
        self.assertEqual(event.status, 'PROCESSED')
        self.assertEqual(event.transformed_data['normalized_source'], 'razorpay')
        self.assertEqual(event.transformed_data['customer_email'], 'user@example.com')

    @override_settings(CELERY_TASK_ALWAYS_EAGER=True, CELERY_TASK_EAGER_PROPAGATES=False)
    def test_7_failed_event_appears_in_audit_endpoint(self):
        fail_payload = {
            'source': 'Shopify',
            'event_type': 'order.created',
            'data': {'force_fail': True}
        }
        event = WebhookEvent.objects.create(
            idempotency_key='idem-fail-001',
            source='Shopify',
            event_type='order.created',
            raw_payload=fail_payload
        )
        try:
            process_webhook_event.apply(args=[str(event.id)])
        except Exception:
            pass
        event.refresh_from_db()
        self.assertEqual(event.status, 'FAILED')
        audit_res = self.client.get(self.failed_url)
        self.assertEqual(audit_res.status_code, 200)
        self.assertEqual(audit_res.json()['failed_count'], 1)
