from django.urls import path
from .views import WebhookIngestView, FailedDeliveryAuditView, AllEventsAuditView

urlpatterns = [
    path('webhooks/ingest/', WebhookIngestView.as_view(), name='webhook-ingest'),
    path('webhooks/failed/', FailedDeliveryAuditView.as_view(), name='webhook-failed-audit'),
    path('webhooks/events/', AllEventsAuditView.as_view(), name='webhook-events-list'),
]
