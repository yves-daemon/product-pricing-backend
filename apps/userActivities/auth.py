# inventory_backend/channels_auth.py (or apps/userActivities/channels_auth.py)
import jwt
from decouple import config
from channels.db import database_sync_to_async
from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser
from urllib.parse import parse_qs

User = get_user_model()


@database_sync_to_async
def get_user_from_token(token_key):
    """
    Attempts to authenticate a user using a JWT token with PyJWT.
    """
    try:
        # Get your JWT secret key from Django config
        # IMPORTANT: Replace 'YOUR_JWT_SECRET_KEY' with the actual setting name if different
        # You might also need to specify the algorithm, e.g., 'HS256'
        payload = jwt.decode(
            token_key,
            config("SECRET_KEY"),  # Or your specific JWT_SECRET_KEY if you have one
            algorithms=["HS256"],
            # Add other validation options as needed, e.g., audience, issuer
        )

        # Assuming your JWT payload contains a 'user_id' or 'id' claim
        user_id = payload.get("user_id")

        if user_id:
            user = User.objects.get(id=user_id)
            return user
        else:
            print("JWT payload missing user_id or id claim.")
            return AnonymousUser()
    except jwt.ExpiredSignatureError:
        print("JWT is expired.")
        return AnonymousUser()
    except jwt.InvalidTokenError as e:
        print(f"Invalid JWT: {e}")
        return AnonymousUser()
    except User.DoesNotExist:
        print("User specified in JWT does not exist.")
        return AnonymousUser()
    except Exception as e:
        print(f"Unhandled error during PyJWT authentication: {e}")
        return AnonymousUser()


class TokenAuthMiddleware:
    """
    Custom middleware to authenticate WebSocket connections using a JWT token
    passed in the query string, validated with PyJWT.
    """

    def __init__(self, inner):
        self.inner = inner

    async def __call__(self, scope, receive, send):
        query_string = scope["query_string"].decode("utf-8")
        query_params = parse_qs(query_string)
        token_key = query_params.get("token", [None])[0]

        if token_key:
            scope["user"] = await get_user_from_token(token_key)
        else:
            scope["user"] = AnonymousUser()

        return await self.inner(scope, receive, send)


def TokenAuthMiddlewareStack(inner):
    return TokenAuthMiddleware(inner)
