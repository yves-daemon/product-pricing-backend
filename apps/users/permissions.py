from rest_framework.permissions import BasePermission, SAFE_METHODS
from rest_framework.exceptions import PermissionDenied
from rest_framework import permissions
from django.contrib.auth.models import Permission
from django.contrib.contenttypes.models import ContentType
from django.utils import timezone
from django.core.cache import cache
import jwt
import arrow
from decouple import config
import logging

logger = logging.getLogger(__name__)

from django.contrib.auth import get_user_model


User = get_user_model()


class TokenRequiredPermission(BasePermission):
    def has_permission(self, request, view):
        access_token = request.headers.get("Authorization")

        if not access_token:
            raise PermissionDenied("Auth token is missing.")

        try:
            decoded_token = jwt.decode(
                access_token, config("SECRET_KEY"), algorithms=["HS256"]
            )

            expiration_time = arrow.get(decoded_token["exp"])
            logger.warning(expiration_time)

            # Set the user on the request

            logged_user = User.objects.filter(
                email=decoded_token.get("email")
            ).first()
            if logged_user:
                request.user = logged_user

                user_data = {
                    "user": request.user,
                    "isSuperuser": request.user.is_superuser,
                    "email": request.user.email,
                }
                cache.set("user", request.user)

                logger.warning(f"Logged in user: {user_data}")

            else:
                raise PermissionDenied("User not found.")

        except jwt.ExpiredSignatureError:
            raise PermissionDenied("Access token has already expired.")
        except jwt.InvalidTokenError as e:
            logger.warning("Invalid token:", str(e))
            raise PermissionDenied("Invalid access token.")

        return True
