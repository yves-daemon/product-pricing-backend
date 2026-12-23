from django.apps import AppConfig
from django.core.signals import setting_changed



class UserActivitiesConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.userActivities"

    def ready(self):
        import apps.userActivities.signals
        
