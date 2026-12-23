from django.shortcuts import render
import datetime
import logging
import arrow
from django.shortcuts import get_object_or_404
from rest_framework.decorators import action, api_view
from rest_framework import viewsets, status, permissions, generics
from rest_framework.response import Response
from django.db import transaction


from apps.userActivities.models import UserActivity
from apps.userActivities.models import Notifications
from apps.users.decorators import check_fields
from apps.users.models import User
from apps.users.permissions import TokenRequiredPermission
from apps.userActivities.serializers import (
    LogEntrySerializer,
    NotificationCreateSerializer,
    NotificationListSerializer,
    UserActivitiesSerializer,
)
from rest_framework.generics import ListAPIView
from django.contrib.admin.models import LogEntry
from django.contrib.contenttypes.models import ContentType
from rest_framework.decorators import action
from django.core.cache import cache

from rest_framework import filters
from apps.products.pagination import CustomPagination
logger = logging.getLogger(__name__)


class UserActivitiesViewset(ListAPIView):
    queryset = UserActivity.objects.select_related("user").order_by("-timestamp")
    permission_classes = [TokenRequiredPermission]
    lookup_field = "uid"
    serializer_class = UserActivitiesSerializer
    pagination_class =  CustomPagination    
    
    def list(self, request, *args, **kwargs):
        queryset = self.filter_queryset(self.get_queryset())
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response(
                {"success": True, "info": serializer.data}
            )
        serializer = self.get_serializer(queryset, many=True)
        return Response(
            {"success": True, "info": serializer.data}, status=status.HTTP_200_OK
        )
        

    

class NotificationViewset(viewsets.ModelViewSet):
    queryset = Notifications.objects.select_related("user").order_by("-timestamp")
    permission_classes = [TokenRequiredPermission]
    lookup_field = "uid"

    def get_serializer_class(self):
        if self.action in ["create", "update", "partial_update", "destroy"]:
            return NotificationCreateSerializer
        return NotificationListSerializer

    
    def list(self, request, *args, **kwargs):
        queryset = self.filter_queryset(self.get_queryset())
        serializer = self.get_serializer(queryset, many=True)
        return Response({"success": True, "info": serializer.data})

    
    def retrieve(self, request, *args, **kwargs):
        instance = self.get_object()
        serializer = self.get_serializer(instance)
        return Response({"success": True, "info": serializer.data})

    
    @check_fields(["user", "message"])
    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        self.perform_create(serializer)
        headers = self.get_success_headers(serializer.data)
        return Response(
            {"success": True, "info": serializer.data},
            status=status.HTTP_201_CREATED,
            headers=headers,
        )

    
    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        self.perform_update(serializer)
        return Response({"success": True, "info": serializer.data})

    
    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        self.perform_destroy(instance)
        return Response({"success": True, "info": "Notification deleted successfully"})

    
    @action(
        methods=["get"],
        url_path="fetch-user-notifications",
        detail=False,
        permission_classes=[TokenRequiredPermission],
    )
    def fetch_user_notifications(self, request, *args, **kwargs):
        user = request.user
        notifications = (
            Notifications.objects.select_related("recipient")
            .filter(recipient=user)
            .order_by("-timestamp")
        )
        serializer = NotificationListSerializer(notifications, many=True)
        return Response({"success": True, "info": serializer.data})

    
    @action(
        methods=["patch"],
        url_path="mark-all-as-read",
        detail=False,
        permission_classes=[TokenRequiredPermission],
    )
    def mark_all_notifications_as_read(self, request, *args, **kwargs):
        user = request.user
        notifications = Notifications.objects.filter(recipient=user)
        notifications.update(is_read=True)
        return Response({"success": True, "info": "All notifications marked as read"})
    
    @action (
        methods=["patch"],
        url_path="mark-notification-as-read/(?P<notification_uid>[^/.]+)",
        detail=False,
        permission_classes=[TokenRequiredPermission],
    )
    def mark_notification_as_read(self, request, *args, **kwargs):
        try:
            notification_uid = kwargs.get("notification_uid")
            user = request.user
            notification = Notifications.objects.filter(uid=notification_uid, recipient=user).first()

            if notification:
                notification.is_read = True
                notification.save(update_fields=["is_read"])

            else:
                return Response({"success": False, "info": "Notification not found"})

            return Response({"success": True, "info": "Notification marked as read"})
        except Notifications.DoesNotExist:
            return Response({"success": False, "info": "Notification not found"})


class LogEntryListView(ListAPIView):
    """
    API endpoint that allows admin logs to be viewed.
    """

    queryset = LogEntry.objects.select_related("user", "content_type").order_by(
        "-action_time"
    )
    serializer_class = LogEntrySerializer
    permission_classes = [TokenRequiredPermission]
    filter_backends = [filters.SearchFilter]
    filterset_fields = {
        "action_time": ["gte", "lte", "exact"],
        "user": ["exact"],
        "content_type": ["exact"],
        "action_flag": ["exact"],
    }
    search_fields = ["object_repr", "change_message"]

    def get_queryset(self):
        queryset = super().get_queryset()

        # Optional: Filter by content type model name
        model_name = self.request.query_params.get("model_name", None)
        if model_name:
            content_type = ContentType.objects.filter(model=model_name).first()
            if content_type:
                queryset = queryset.filter(content_type=content_type)

        return queryset

    # 
    def list(self, request, *args, **kwargs):
        queryset = self.filter_queryset(self.get_queryset())
        serializer = self.get_serializer(queryset, many=True)
        return Response({"success": True, "info": serializer.data})
