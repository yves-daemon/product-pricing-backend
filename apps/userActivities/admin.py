from django.contrib import admin
from apps.userActivities.models import Notifications,UserActivity

# Register your models here.


@admin.register(UserActivity)
class UserActivityAdmin(admin.ModelAdmin):
    list_display = tuple(field.name for field in UserActivity._meta.fields)
    list_per_page = 10
    

@admin.register(Notifications)
class NotificationsAdmin(admin.ModelAdmin):
    list_display = tuple(field.name for field in Notifications._meta.fields)
    list_per_page = 10
