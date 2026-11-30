import os
from celery import Celery

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'webhook_hub.settings')

app = Celery('webhook_hub')
app.config_from_object('django.conf:settings', namespace='CELERY')
app.autodiscover_tasks()
