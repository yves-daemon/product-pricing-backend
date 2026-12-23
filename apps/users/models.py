import arrow
from django.db import models
from django.contrib.auth.models import AbstractUser
from django.contrib.auth.hashers import make_password
from django.utils.translation import gettext_lazy as t
import uuid
from django.contrib.auth.models import Permission
from apps.users.tasks import send_login_credentials
from django.contrib.auth.models import Group
from decouple import config


# Create your models here.
class UserRole(models.Model):
    uid = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    name = models.CharField(
        max_length=30,
        verbose_name=t("User's Role"),
    )
    label = models.CharField(max_length=100, null=True, blank=True)
    permissions = models.ManyToManyField(
        Permission,
        blank=True,
    )
    description = models.TextField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = t("User Role")
        verbose_name_plural = t("User Roles")
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.name}"




class Department(models.Model):
    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        INACTIVE = "inactive", "Inactive"

    uid = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    name = models.CharField(max_length=255)
    description = models.TextField(null=True, blank=True)
    status = models.CharField(
        max_length=200, choices=Status.choices, default=Status.ACTIVE
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Department"
        verbose_name_plural = "Departments"
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return self.name


class User(AbstractUser):
    class UserStatus(models.TextChoices):
        ACTIVE = "active", "Active"
        INACTIVE = "inactive", "Inactive"
        SUSPENDED = "suspended", "Suspended"

    username = models.CharField(max_length=255, unique=True, null=True, blank=True)
    uid = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)
    password = models.CharField(max_length=255, null=True, blank=True)
    role = models.ForeignKey(
        UserRole,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
    )
    profile = models.ImageField(upload_to="profiles", null=True, blank=True)
    phone_number = models.CharField(max_length=120,null=True, blank=True)
    address = models.CharField(max_length=120,null=True, blank=True)
    department = models.ForeignKey(
        Department, on_delete=models.SET_NULL, null=True, blank=True
    )
    status = models.CharField(
        max_length=200, choices=UserStatus.choices, default=UserStatus.ACTIVE
    )

    login_enabled = models.BooleanField(default=False)
    password_changed = models.BooleanField(default=False)
    password_expiry = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "User"
        verbose_name_plural = "Users"
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return self.username or self.email

    def generate_temporal_password(self):
        passw = config("TEMPORAL_PASSWORD")
        hashed_password = make_password(passw)
        send_login_credentials(self.email, passw, self.phone_number)
        return hashed_password

    def save(self, *args, **kwargs):
        if not self.password:
            self.password = self.generate_temporal_password()
            self.password_expiry = arrow.now().shift(days=+3).datetime
            self.login_enabled = False

        super().save(*args, **kwargs)

    def is_password_expired(self):
        return arrow.now() > arrow.get(self.password_expiry)