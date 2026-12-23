import os
from celery import Celery
from celery.schedules import timedelta
from decouple import config

# Set the default Django settings module
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "price_automation.settings")

app = Celery("price_automation")

# Load task modules from all registered Django app configs
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()

app.conf.beat_scheduler = "django_celery_beat.schedulers.DatabaseScheduler"

@app.task(bind=True, ignore_result=True)
def debug_task(self):
    print(f"Request: {self.request!r}")