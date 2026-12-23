import logging
from rest_framework.response import Response
import jwt
import arrow
from decouple import config
from django.core.cache import cache
from apps.users.tasks import send_notification
import random
from django.contrib.auth import get_user_model
from django.core.exceptions import ObjectDoesNotExist
from django.contrib.auth.hashers import make_password, check_password


User = get_user_model()

logger = logging.getLogger(__name__)


class Authenticator:
    def generate_token(self, email=None, phone_number=None):
        # Determine the field and value to query the user
        if email:
            field = "email"
            value = email
        elif phone_number:
            field = "phone_number"
            value = phone_number
        else:
            raise ValueError("Either email or phone_number must be provided")

        try:
            # Fetch the user from the database
            user = User.objects.get(**{field: value})
        except ObjectDoesNotExist:
            raise ValueError("User not found")

        # Prepare the payload for the JWT
        payload = {
            "user_uid": str(user.uid),
            "user_id": user.id,
            "full_name": f"{user.first_name} {user.last_name}",
            "email": user.email,
            "exp": arrow.utcnow().shift(days=30).datetime,
            "iat": arrow.utcnow().datetime,
        }

        # Fetch the secret key from environment variables
        secret_key = config("SECRET_KEY")
        if not secret_key:
            raise ValueError("SECRET_KEY is not configured in the environment")

        # Generate the JWT
        token = jwt.encode(payload, secret_key, algorithm="HS256")
        return token

    def generate_otp(self):
        rand = random.randint(10000, 99999)
        return rand

    def send_otp(self, email=None, phone=None):
        try:
            otp = self.generate_otp()
            logger.info(f"Generated OTP: {otp}")

            if email:
                # Store OTP in cache with email as the key
                cache.set(email, otp, timeout=300)
                context = {"template": "otp", "context": {"otp": otp}}
                # Send OTP via email
                mail = send_notification.delay(
                    medium="email", recipient=email, context=context
                )
                logger.warning(f"Email notification sent: {mail}")
            elif phone:
                # Store OTP in cache with phone as the key
                cache.set(phone, otp, timeout=300)
                sms = send_notification.delay(
                    medium="sms",
                    recipient=phone,
                    message=f"Your Pro Stash OTP code is {otp},Otp expires in 5 minutes, do not share with anyone",
                )
                logger.warning(f"SMS notification sent: {sms}")
            else:
                raise ValueError("Either email or phone must be provided")

            return otp
        except Exception as e:
            logger.error(f"Error sending OTP: {str(e)}")
            # Return a consistent response in case of error
            return {"success": False, "info": "Error sending OTP"}

    def verify_otp(self, user_entered_otp, email=None, phone=None):
        cache_key = email if email else phone
        attempt_key = f"{cache_key}_attempts"  # Key for tracking attempts

        # Get current attempt count
        attempts = cache.get(attempt_key, 0)

        # Check if maximum attempts reached
        if attempts >= 4:
            # Clear both OTP and attempts cache
            cache.delete(cache_key)
            cache.delete(attempt_key)
            return "Maximum attempts reached. Please request a new OTP."

        stored_otp = cache.get(cache_key)
        logger.warning(f"Stored OTP for {cache_key}: {stored_otp}")

        # If no OTP is found for the given email, return False
        if stored_otp is None:
            return "Kindly click the resend button to continue"

        # Convert the user-entered OTP to an integer for comparison
        try:
            user_otp = int(user_entered_otp)
        except ValueError:
            # If the user-entered OTP is not a valid integer, increment attempt and return False
            cache.set(attempt_key, attempts + 1)
            return False

        # Compare the stored OTP with the user-entered OTP
        if stored_otp != user_otp:
            # Increment attempt count on failed attempt
            cache.set(attempt_key, attempts + 1)
            return False
        else:
            # Clear attempts cache on successful verification
            cache.delete(attempt_key)
            return True

    # to be used for the forgot password verification
    def forgot_verify_otp(self, user_entered_otp, email=None, phone=None):
        # Determine the cache key based on email or phone
        cache_key = email if email else phone
        if not cache_key:
            return Response(
                {
                    "success": False,
                    "info": "Either email or phone is required for OTP verification",
                },
                status=400,
            )

        # Retrieve the stored OTP from the cache
        stored_otp = cache.get(cache_key)
        logger.warning(f"Stored OTP for {cache_key}: {stored_otp}")

        if stored_otp is None:
            return Response(
                {
                    "success": False,
                    "info": "Kindly click the resend button to continue",
                },
                status=400,
            )

        try:
            # Convert user-entered OTP to integer
            user_otp = int(user_entered_otp)
        except (ValueError, TypeError):
            return {
                "success": False,
                "info": "Invalid OTP format. Please enter a valid OTP.",
            }

        # Check if the OTP matches
        if stored_otp != user_otp:
            retries_key = f"retries:{cache_key}"
            retries = cache.get(retries_key, 0)
            retries += 1
            cache.set(retries_key, retries, timeout=300)  # Set retries with a timeout

            if retries > 4:
                logger.warning(f"Max retries reached for {cache_key}")
                cache.delete(cache_key)  # Delete the OTP
                cache.delete(retries_key)  # Delete the retries count
                return Response(
                    {
                        "success": False,
                        "info": "Max retries reached. Kindly click the resend button to continue.",
                    },
                    status=400,
                )
            else:
                return Response(
                    {
                        "success": False,
                        "info": "Invalid OTP",
                    },
                    status=400,
                )

        # OTP verification successful
        cache.delete(cache_key)  # Delete the OTP
        cache.delete(f"retries:{cache_key}")  # Reset retries
        return Response(
            {
                "success": True,
                "info": "OTP verified successfully",
            },
            status=200,
        )
    

            