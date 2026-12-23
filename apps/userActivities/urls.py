from django.urls import path, include
from rest_framework.routers import DefaultRouter
from apps.userActivities.views import LogEntryListView, NotificationViewset,UserActivitiesViewset

router = DefaultRouter()
# router.register(r"user-activities", LogEntryListView, basename="user-activity")
router.register(r"notifications", NotificationViewset, basename="notification")


urlpatterns = [
    path("", include(router.urls)),
    path("user-activities/", UserActivitiesViewset.as_view(), name="user-activity-list"),
]
