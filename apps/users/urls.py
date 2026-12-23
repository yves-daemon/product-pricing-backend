from django.urls import path,include
from rest_framework.routers import DefaultRouter
from apps.users.views import (
    UserRoleViewset,
    DepartmentViewset,
    UserViewset
)

router = DefaultRouter()

router.register(r'roles', UserRoleViewset, basename='roles')
router.register(r'departments', DepartmentViewset, basename='departments')
router.register(r'users', UserViewset, basename='users')

urlpatterns = [
    path('', include(router.urls))
]