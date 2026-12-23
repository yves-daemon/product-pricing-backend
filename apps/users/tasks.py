from celery import shared_task
from decouple import config
import logging
import requests
from post_office import mail

logger = logging.getLogger(__name__)


@shared_task
def send_notification(medium, recipient, context=None, message=None):
    try:
        if medium == "email":
            # Send email notification
            template = context.get("template")
            if not template:
                logger.error("Email template not provided in context")
                return {"success": False, "info": "Email template not provided"}

            mailer = mail.send(
                recipient,
                config("DEFAULT_FROM_EMAIL"),
                template=template,
                context=context.get("context", {}),
                priority="now",
            )
            logger.info(f"Email notification sent to {recipient}")
            return {"success": True, "info": "Email sent successfully"}

        elif medium == "sms":
            # Send SMS notification
            apiKey = config("SMS_KEY")

            endPoint = "https://sms.arkesel.com/sms/api"
            params = {
                "action": "send-sms",
                "api_key": apiKey,
                "to": recipient,
                "from": "Prostash",
                "sms": message,
            }
            response = requests.get(endPoint, params=params)
            data = response.json()
            logger.warning(f"sms response: {data['code']}")

            if data["code"] == "ok":
                logger.warning(f"SMS notification sent to {recipient}")
                return {"success": True, "info": "SMS sent successfully", "data": data}
            else:
                logger.warning(f"Failed to send SMS to {recipient}: {data}")
                return {"success": False, "info": "Failed to send SMS", "data": data}

        else:
            logger.warning(
                "Neither context (for email) nor message (for SMS) was provided"
            )
            return {"success": False, "info": "No context or message provided"}

    except Exception as e:
        logger.error(f"Error sending notification: {str(e)}")
        return {"success": False, "info": f"Error sending notification: {str(e)}"}
    


@shared_task
def send_login_credentials(email, password, phone=None):
    context = {
        "template": "login-credentials",
        "context": {
            "email": email,
            "password": password,
        },
    }
    if phone:
        send_notification.delay(
            medium="sms",
            recipient=phone,
            message=f"Your login credentials are email: {email}, password: {password}",
        )

    send_notification.delay(medium="email", recipient=email, context=context)