import logging
from apps.userActivities.models import Notifications
from celery import shared_task
from django.db import transaction
from apps.users.decorators import with_schema, set_search_path
from django.core.cache import cache
from channels.layers import get_channel_layer
from asgiref.sync import async_to_sync, sync_to_async
from .models import Notifications


from apps.users.models import User

logger = logging.getLogger(__name__)

from uuid import UUID
from django.core.exceptions import ValidationError


@sync_to_async
def _create_notification_in_db(org_slug, sender_user, recipient_user, message):
    """
    Synchronous helper to create the notification in the database
    within the correct tenant schema.
    """
    try:
        with set_search_path(org_slug):
            logger.warning(
                f"Creating notification for user {recipient_user.uid} in schema {org_slug}."
            )
            with transaction.atomic():
                notification = Notifications.objects.create(
                    user=sender_user,  # The user who initiated the notification (e.g., creating a post)
                    recipient=recipient_user,  # The user who receives the notification
                    message=message,
                    is_read=False,
                )
                logger.warning(
                    f"Notification created for user {recipient_user.uid} in schema {org_slug}."
                )
                return notification
    except Exception as e:
        logger.error(
            f"Error creating notification for {recipient_user.uid} in schema {org_slug}: {e}"
        )
        return None


async def create_notification(
    sender_user: User,
    recipient_user: User,
    message: str,
):
    """
    Asynchronously creates a notification in the database and sends it
    via Django Channels to the recipient's WebSocket.

    Args:
        sender_user (User): The user who caused the notification (e.g., created a comment).
        recipient_user (User): The user who should receive the notification.
        message (str): The notification message text.
        org_slug (str): The organization slug (schema name) for multi-tenancy.
    Returns:
        bool: True if the notification was sent successfully, False otherwise.
    """
    if not recipient_user:
        logger.error("Recipient user or organization slug is missing for notification.")
        return False

    org_slug = recipient_user.org_slug

    # 1. Create the notification record in the database
    logger.warning("attempting to create notification")
    notification = await _create_notification_in_db(
        org_slug, sender_user, recipient_user, message
    )
    logger.warning("notification created")

    if not notification:
        logger.error(
            "Failed to create notification record in the database. Aborting WebSocket send."
        )
        return False

    # 2. Get the Channel Layer instance
    channel_layer = get_channel_layer()
    if not channel_layer:
        logger.error("Django Channel Layer not configured.")
        return False

    # 3. Define the recipient's group name
    # This must match the room_group_name defined in NotificationConsumer
    group_name = recipient_user.email.split("@")[0]
    recipient_group_name = f"notify_{group_name}"

    # 4. Construct the message payload for the consumer
    # This 'data' payload will be passed to the 'send_notification' method of the consumer
    # and then directly sent to the client.
    message_payload = {
        "type": "send_notification",  # This maps to the consumer method (send_notification)
        "data": {  # This is the actual data sent to the client
            "type": "notification.message",  # A client-side specific type for UI handling (e.g., pop-up, list update)
            "id": notification.id,
            "message": notification.message,
            "is_read": notification.is_read,
            "timestamp": notification.timestamp.isoformat(),
            "user": {  # Information about the sender
                "id": sender_user.id,
                "uid": str(sender_user.uid),
                "full_name": (
                    sender_user.get_full_name() or sender_user.username
                    if sender_user
                    else "System"
                ),
            },
            "recipient": {  # Information about the recipient (redundant, but good for client consistency)
                "id": recipient_user.id,
                "uid": str(recipient_user.uid),
                "full_name": recipient_user.get_full_name() or recipient_user.username,
            },
        },
    }

    try:
        # 5. Send the message to the recipient's channel group
        await channel_layer.group_send(recipient_group_name, message_payload)
        logger.info(
            f"Notification {notification.uid} sent to WebSocket group {recipient_group_name}."
        )
        return True
    except Exception as e:
        logger.error(
            f"Error sending notification {notification.uid} to channel layer for user {recipient_user.uid}: {e}"
        )
        return False
