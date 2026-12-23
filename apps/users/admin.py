from django.contrib import admin
from apps.users.models import Department, UserRole, User
# Register your models here.

@admin.register(Department)
class DepartmentAdmin(admin.ModelAdmin):
    list_display = tuple(field.name for field in Department._meta.fields)
    list_per_page = 10
    search_fields = ["name"]

@admin.register(UserRole)
class UserRoleAdmin(admin.ModelAdmin):
    list_display = tuple(field.name for field in UserRole._meta.fields)
    list_per_page = 10
    search_fields = ["name"]


@admin.register(User)
class UserAdmin(admin.ModelAdmin):
    list_display = tuple(field.name for field in User._meta.fields)
    list_per_page = 10
    search_fields = ["email", "first_name", "last_name"]

