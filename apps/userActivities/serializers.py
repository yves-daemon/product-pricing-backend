from rest_framework import serializers
from django.contrib.admin.models import LogEntry
from django.contrib.contenttypes.models import ContentType
from apps.userActivities.models import Notifications, UserActivity


class UserActivitiesSerializer(serializers.ModelSerializer):
    user = serializers.SerializerMethodField()

    def get_user(self, obj):
        if obj.user:
            return {
                "id": obj.user.id,
                "uid": obj.user.uid,
                "full_name": f"{obj.user.first_name} {obj.user.last_name}",
            }
        else:
            return None

    class Meta:
        model = UserActivity
        fields = "__all__"


class NotificationCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Notifications
        fields = "__all__"


class NotificationListSerializer(serializers.ModelSerializer):
    user = serializers.SerializerMethodField()
    recipient = serializers.SerializerMethodField()

    def get_user(self, obj):
        if obj.user:
            return {
                "id": obj.user.id,
                "uid": obj.user.uid,
                "full_name": f"{obj.user.first_name} {obj.user.last_name}",
            }
        else:
            return None

    def get_recipient(self, obj):
        if obj.recipient:
            return {
                "id": obj.recipient.id,
                "uid": obj.recipient.uid,
                "full_name": f"{obj.recipient.first_name} {obj.recipient.last_name}",
            }
        else:
            return None

    class Meta:
        model = Notifications
        fields = "__all__"


class ContentTypeSerializer(serializers.ModelSerializer):
    class Meta:
        model = ContentType
        fields = ["id", "app_label", "model"]


class LogEntrySerializer(serializers.ModelSerializer):
    content_type = ContentTypeSerializer(read_only=True)
    user = serializers.StringRelatedField()
    action_flag_display = serializers.CharField(
        source="get_action_flag_display", read_only=True
    )

    class Meta:
        model = LogEntry
        fields = [
            "id",
            "action_time",
            "user",
            "content_type",
            "object_id",
            "object_repr",
            "action_flag",
            "action_flag_display",
            "change_message",
        ]
