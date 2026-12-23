import arrow
import threading
import logging

from django.db.models.signals import post_save, post_delete
from django.apps import apps
from django.core.cache import cache
from apps.userActivities.models import UserActivity

logger = logging.getLogger(__name__)

# Exclude system apps
excluded_apps = {
    "auth",
    "contenttypes",
    "admin",
    "sessions",
    "django_celery_results",
    "django_celery_beat",
    "post_office",
    "userActivities",
}

# Get all models except excluded ones
models_to_track = [
    model for model in apps.get_models() if model._meta.app_label not in excluded_apps
]

# Thread-local data to store request info
_request_local = threading.local()


def get_current_request():
    return getattr(_request_local, "request", None)


def set_current_request(request):
    _request_local.request = request
