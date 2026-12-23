import logging
import arrow
import threading
from django.utils.deprecation import MiddlewareMixin
from django.core.cache import cache
import jwt
from apps.userActivities.models import UserActivity
from apps.users.models import User
from .signals import set_current_request
from decouple import config
from django.contrib.auth.models import AnonymousUser

logger = logging.getLogger(__name__)

_thread_locals = threading.local()


class LogRequestsMiddleware(MiddlewareMixin):
    """Middleware to log non-GET requests and save them in batch"""

    def _map_method_to_action(self, method: str) -> str:
        method = method.upper()
        if method == "POST":
            return "create"
        elif method in ("PUT", "PATCH"):
            return "update"
        elif method == "DELETE":
            return "delete"
        return None

    def _get_client_ip(self, request):
        ip = request.META.get("HTTP_X_FORWARDED_FOR")
        if ip:
            ip = ip.split(",")[0]
        else:
            ip = request.META.get("REMOTE_ADDR")
        return ip

    def _get_user_from_jwt(self, request):
        """Decode JWT token and fetch the user safely"""
        auth_header = request.headers.get("Authorization")

        if not auth_header:
            return None

        try:
            decoded = jwt.decode(
                auth_header,
                config("SECRET_KEY"),
                algorithms=["HS256"]
            )
            email = decoded.get("email")
            if not email:
                return None

            return User.objects.filter(email=email).first()
        except jwt.InvalidTokenError as e:
            logger.warning(f"Invalid JWT token: {e}")
            return None
        except Exception as e:
            logger.error(f"Unexpected error decoding JWT: {e}")
            return None

    def _get_request_status(self, response):
        status_code = getattr(response, "status_code", 500)
        return "Failed" if status_code >= 400 else "Success"

    def process_view(self, request, view_func, view_args, view_kwargs):
        set_current_request(request)
        _thread_locals.activities = []

        # Try to get user from JWT or Django's request
        user = self._get_user_from_jwt(request) or (
            request.user if not isinstance(request.user, AnonymousUser) else None
        )

        now = arrow.utcnow()
        action_type = self._map_method_to_action(request.method)

        if action_type:
            activity_data = {
                "action_type": action_type,
                "description": f"{action_type.upper()} {request.path}",
                "ip_address": self._get_client_ip(request),
                "user_agent": request.META.get("HTTP_USER_AGENT"),
                "timestamp": now.datetime,
                "user": user,  # store the user reference (can be None)
            }
            _thread_locals.activities.append(activity_data)

        return None

    def process_response(self, request, response):
        try:
            activities_data = getattr(_thread_locals, "activities", [])
            if activities_data:
                request_status = self._get_request_status(response)

                objs = []
                for activity_data in activities_data:
                    user = activity_data.pop("user", None)
                    # Only include user if it's a valid User instance
                    if isinstance(user, User):
                        objs.append(
                            UserActivity(
                                **activity_data,
                                request_status=request_status,
                                user=user
                            )
                        )
                    else:
                        objs.append(
                            UserActivity(
                                **activity_data,
                                request_status=request_status
                            )
                        )

                if objs:
                    UserActivity.objects.bulk_create(objs, ignore_conflicts=True)
                    logger.debug(f"Saved {len(objs)} activities in batch.")

        except Exception as e:
            logger.error(f"Failed to batch save activities: {e}")
        finally:
            if hasattr(_thread_locals, "activities"):
                del _thread_locals.activities
            set_current_request(None)

        return response
