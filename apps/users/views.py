import logging
import arrow
from apps.users.auth import Authenticator
from apps.users.permissions import TokenRequiredPermission
from apps.users.models import Department, UserRole, User
from django.db.models import Q
from django.shortcuts import get_object_or_404
from apps.users.decorators import check_fields
from django.core.cache import cache
from rest_framework.response import Response
from rest_framework import status, permissions, generics
from rest_framework.decorators import action
from django.contrib.auth.hashers import make_password,check_password
from rest_framework import viewsets

from apps.users.serializers import (
    UserRoleSerializer,
    UserRoleListSerializer,
    DepartmentCreateUpdateSerializer,
    DepartmentListSerializer,
    UserCreateUpdateSerializer,
    UserListSerializer,

)
from django.contrib.auth import login


# Create your views here.
auth = Authenticator()
logger = logging.getLogger(__name__)


class UserRoleViewset(viewsets.ModelViewSet):
    queryset = UserRole.objects.all()
    permission_classes = [TokenRequiredPermission]
    lookup_field = "uid"

    def get_serializer_class(self):
        if self.action in ["create", "update", "partial_update"]:
            return UserRoleSerializer
        return UserRoleListSerializer

    def list(self, request, *args, **kwargs):
        queryset = self.filter_queryset(self.get_queryset())
        serializer = self.get_serializer(queryset, many=True)
        return Response(
            {"success": True, "info": serializer.data}, status=status.HTTP_200_OK
        )

    def retrieve(self, request, *args, **kwargs):
        instance = self.get_object()
        serializer = self.get_serializer(instance)
        return Response(
            {"success": True, "info": serializer.data}, status=status.HTTP_200_OK
        )

    @check_fields(["name"])
    def create(self, request, *args, **kwargs):
        try:
            data = request.data
            name = data.get("name")
            description = data.get("description")
            # permissions = data.get("permissions", [])

            role = UserRole.objects.filter(name=name)

            if role.exists():
                return Response(
                    {"success": False, "info": "user role already exists"},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            serializer = self.get_serializer(data=data)
            serializer.is_valid(raise_exception=True)
            serializer.save()
            return Response(
                {"success": True, "info": "User role created successfully"},
                status=status.HTTP_200_OK,
            )

        except Exception as e:
            logger.warning(str(e))
            return Response(
                {
                    "success": True,
                    "info": "An error occured whilst processing your request",
                },
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

class DepartmentViewset(viewsets.ModelViewSet):
    queryset = Department.objects.all()
    permission_classes = [TokenRequiredPermission]
    lookup_field = "uid"

    def get_serializer_class(self):
        if self.action in ["create", "update", "partial_update"]:
            return DepartmentCreateUpdateSerializer
        return DepartmentListSerializer

    def list(self, request, *args, **kwargs):
        queryset = self.filter_queryset(self.get_queryset())
        serializer = self.get_serializer(queryset, many=True)
        return Response(
            {"success": True, "info": serializer.data}, status=status.HTTP_200_OK
        )

    def retrieve(self, request, *args, **kwargs):
        instance = self.get_object()
        serializer = self.get_serializer(instance)
        return Response(
            {"success": True, "info": serializer.data}, status=status.HTTP_200_OK
        )

    @check_fields(["name", "manager"])
    def create(self, request, *args, **kwargs):
        try:
            data = request.data
            name = data.get("name")

            if Department.objects.filter(name=name).exists():
                return Response(
                    {"success": False, "info": "department already exists"},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            serializer = self.get_serializer(data=data)
            serializer.is_valid(raise_exception=True)
            serializer.save()

            return Response(
                {"success": True, "info": "Department created successfully"},
                status=status.HTTP_201_CREATED,
            )

        except Exception as e:
            logger.error(str(e), exc_info=True)
            return Response(
                {
                    "success": False,
                    "info": "An error occurred while processing your request",
                },
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )
        

class UserViewset(viewsets.ModelViewSet):
    queryset = User.objects.all()
    permission_classes = [TokenRequiredPermission]
    lookup_field = "uid"

    def get_serializer_class(self):
        if self.action in ["create", "update", "partial_update"]:
            return UserCreateUpdateSerializer
        return UserListSerializer

    def list(self, request, *args, **kwargs):
        if request.user.role.name not in ["admin", "super_admin"]:
            queryset = self.filter_queryset(self.get_queryset()).exclude(
                Q(role__name="admin") | Q(role__name="super_admin")
            )
        else:
            queryset = self.filter_queryset(self.get_queryset())
        serializer = self.get_serializer(queryset, many=True)
        return Response(
            {"success": True, "info": serializer.data}, status=status.HTTP_200_OK
        )

    def retrieve(self, request, *args, **kwargs):
        instance = self.get_object()
        serializer = self.get_serializer(instance)
        return Response(
            {"success": True, "info": serializer.data}, status=status.HTTP_200_OK
        )
    
    @check_fields(["first_name", "last_name", "email", "role"])
    def create(self, request, *args, **kwargs):
        try:
            data = request.data

            if User.objects.filter(email=data.get("email")).exists():
                return Response(
                    {"success": False, "info": "user already exists"},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            if not UserRole.objects.filter(id=data.get("role")).exists():
                return Response(
                    {"success": False, "info": "user role does not exist"},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            
            if data.get("password"):
                data["password"] = make_password(data.get("password"))

            serializer = self.get_serializer(data=data)
            serializer.is_valid(raise_exception=True)
            serializer.save()

            return Response(
                {"success": True, "info": "User created successfully"},
                status=status.HTTP_201_CREATED,
            )

        except Exception as e:
            logger.error(str(e), exc_info=True)
            return Response(
                {
                    "success": False,
                    "info": "An error occurred while processing your request",
                },
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )
        

    @action(
        detail=False,
        methods=["post"],
        permission_classes=[permissions.AllowAny],
        url_path="update-password",
    )
    def update_password(self, request, *args, **kwargs):
        try:
            data = request.data
            email = data.get("email")
            password = data.get("password")
            password_confirm = data.get("confirm_password")

            if password != password_confirm:
                return Response(
                    {"success": False, "info": "passwords do not match"},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            
            user = User.objects.filter(email=email).first()

            if not user:
                return Response(
                    {"success": False, "info": "user does not exist"},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            user.password = make_password(password)
            user.save()

            return Response(
                {"success": True, "info": "Password updated successfully"},
                status=status.HTTP_200_OK,
            )

        except Exception as e:
            logger.error(str(e), exc_info=True)
            return Response(
                {
                    "success": False,
                    "info": "An error occurred while processing your request",
                },
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )
        
    @action(
        detail=False,
        methods=["post"],
        permission_classes=[permissions.AllowAny],
        url_path="reset-password",
    )
    def reset_password(self, request, *args, **kwargs):
        try:
            data = request.data
            email = data.get("email")
            password = data.get("password")
            password_confirm = data.get("confirm_password")

            if password != password_confirm:
                return Response(
                    {"success": False, "info": "passwords do not match"},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            
            user = User.objects.filter(email=email).first()

            if not user:
                return Response(
                    {"success": False, "info": "user does not exist"},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            user.password = make_password(password)
            user.password_changed = True
            user.login_enabled = True
            user.save()

            return Response(
                {"success": True, "info": "Password updated successfully"},
                status=status.HTTP_200_OK,
            )

        except Exception as e:
            logger.error(str(e), exc_info=True)
            return Response(
                {
                    "success": False,
                    "info": "An error occurred while processing your request",
                },
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )
        
    @action(
        detail=False,
        methods=["post"],
        permission_classes=[permissions.AllowAny],
        url_path="send-otp",
    )
    def forgot_password(self, request, *args, **kwargs):
        try:
            data = request.data
            email = data.get("email")

            user = User.objects.filter(email=email).first()

            if not user:
                return Response(
                    {"success": False, "info": "user does not exist"},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            auth.send_otp(email=email)
            return Response(
                {"success": True, "info": "OTP sent successfully"},
                status=status.HTTP_200_OK,
            )

        except Exception as e:
            logger.error(str(e), exc_info=True)
            return Response(
                {
                    "success": False,
                    "info": "An error occurred while processing your request",
                },
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )
        

    @action(
        detail=False,
        methods=["post"],
        permission_classes=[permissions.AllowAny],
        url_path="verify-otp",
    )
    def verify_otp(self, request, *args, **kwargs):
        try:
            data = request.data
            email = data.get("email")
            otp = data.get("otp")

            resp = auth.verify_otp(email=email, user_entered_otp=otp)

            if resp == True:
                return Response(
                    {"success": True, "info": "OTP verified successfully"},
                    status=status.HTTP_200_OK,
                )
            
            elif resp == False:
                return Response(
                    {"success": False, "info": "OTP verification failed"},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            
            else:
                return Response(
                    {"success": False, "info": "OTP verification failed, please try again"},
                    status=status.HTTP_400_BAD_REQUEST,
                )

        except Exception as e:
            logger.error(str(e), exc_info=True)
            return Response(
                {
                    "success": False,
                    "info": "An error occurred while processing your request",
                },
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )
        

    @action(
        detail=False,
        methods=["post"],
        permission_classes=[permissions.AllowAny],
        url_path="login-user",
    )
    def login_user(self, request, *args, **kwargs):
        try:
            data = request.data
            email = data.get("email")
            password = data.get("password")

            user = User.objects.filter(email=email).first()

            if not user:
                return Response(
                    {"success": False, "info": "user does not exist"},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            # if not user.login_enabled:
            #     return Response(
            #         {"success": False, "info": "Login disabled"},
            #         status=status.HTTP_400_BAD_REQUEST,
            #     )

            if not check_password(password, user.password):
                return Response(
                    {"success": False, "info": "Invalid credentials"},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            
            user.last_login = arrow.utcnow().datetime
            user.save()

            token = auth.generate_token(email=email)
            response_data = {
                "success": True,
                "info": "User logged in successfully",
                "token": token,
                "password_changed": user.password_changed,
                "user_data" : {
                    "user_uid": str(user.uid),
                    "full_name": f"{user.first_name} {user.last_name}",
                    "email": user.email,
                    "role": user.role.name,
                }
            }

           
            return Response(response_data,status=status.HTTP_200_OK)

        except Exception as e:
            logger.error(str(e), exc_info=True)
            return Response(
                {
                    "success": False,
                    "info": "An error occurred while processing your request",
                },
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

    