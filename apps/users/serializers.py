from rest_framework import serializers
from decouple import config
from apps.users.models import Department, UserRole, User
from drf_spectacular.utils import extend_schema_field


class UserRoleSerializer(serializers.ModelSerializer):
    class Meta:
        model = UserRole
        fields = "__all__"


class UserRoleListSerializer(serializers.ModelSerializer):

    class Meta:
        model = UserRole
        fields = "__all__"


class UserCreateUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = "__all__"


class DepartmentCreateUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Department
        fields = "__all__"


class DepartmentListSerializer(serializers.ModelSerializer):
    employees = serializers.SerializerMethodField()

    @extend_schema_field(serializers.IntegerField())
    def get_employees(self, obj):
        uses = User.objects.filter(department=obj).count()
        return uses

    @extend_schema_field(
        {
            "type": "object",
            "properties": {
                "id": {"type": "integer"},
                "uid": {"type": "string"},
                "full_name": {"type": "string"},
            },
        }
    )
    class Meta:
        model = Department
        fields = "__all__"


class UserListSerializer(serializers.ModelSerializer):
    role = serializers.SerializerMethodField()
    profile = serializers.SerializerMethodField()
    department = DepartmentListSerializer()
    last_login = serializers.DateTimeField(format="%Y-%m-%d %H:%M:%S", read_only=True)

    @extend_schema_field(UserRoleSerializer())
    def get_role(self, obj):
        if obj.role:
            return {"id": obj.role.id, "uid": obj.role.uid, "name": obj.role.name}
        else:
            return None

    @extend_schema_field(serializers.URLField())
    def get_profile(self, obj):
        if obj.profile:
            return config("BASE_URL") + obj.profile.url
        else:
            return None

    class Meta:
        model = User
        fields = "__all__"
