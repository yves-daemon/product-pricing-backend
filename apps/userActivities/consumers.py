import json
import logging
from uuid import UUID
from channels.generic.websocket import AsyncWebsocketConsumer
from asgiref.sync import sync_to_async
from django.contrib.auth import get_user_model
from django.db import transaction
from .models import Notifications

logger = logging.getLogger(__name__)
User = get_user_model()


class NotificationConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        auth_user = self.scope["user"]
        logger.info(
            f"Attempting WebSocket connection for user: {auth_user.username if auth_user.is_authenticated else 'Anonymous'}"
        )

        if not auth_user.is_authenticated:
            logger.warning("WebSocket rejected: User not authenticated.")
            await self.close(code=4001)
            return

        try:
            # Fetch user directly (no schema context)
            self.user = await sync_to_async(User.objects.get)(pk=auth_user.pk)
        except User.DoesNotExist:
            logger.error("User %s not found. Closing connection.", auth_user.username)
            await self.close(code=4001)
            return
        except Exception as e:
            logger.exception("Error fetching user %s during connect: %s", auth_user.username, str(e))
            await self.close(code=4002)
            return

        # Define the room group name using the user's unique email prefix
        group_name = self.user.email.split("@")[0]
        self.room_group_name = f"notify_{group_name}"

        try:
            await self.channel_layer.group_add(self.room_group_name, self.channel_name)
            await self.accept()
            logger.info("WebSocket connected for user %s.", self.user.username)
        except Exception as e:
            logger.exception("Error establishing connection for user %s: %s", self.user.username, str(e))
            await self.close(code=4002)

    async def disconnect(self, close_code):
        if hasattr(self, "user") and self.user.is_authenticated:
            logger.info("WebSocket disconnected for user %s (code: %s).", self.user.username, close_code)
            await self.channel_layer.group_discard(self.room_group_name, self.channel_name)
        else:
            logger.info("Anonymous WebSocket disconnected (code: %s).", close_code)

    async def receive(self, text_data):
        try:
            data = json.loads(text_data)
            message_type = data.get("type")

            if message_type == "mark_notification_read":
                await self.handle_mark_read(data)
            elif message_type == "subscribe":
                await self.handle_subscription(data)
            else:
                logger.warning("Unknown message type received: %s", message_type)
                await self.send_error("Unknown message type. Please send a valid message type.")
        except json.JSONDecodeError:
            await self.send_error("Invalid JSON format.")
        except Exception as e:
            logger.exception("Unexpected error processing message: %s", str(e))
            await self.send_error("Internal server error while processing your request.")

    async def handle_mark_read(self, data):
        """Handle requests from the client to mark a notification as read."""
        if not self.user.is_authenticated:
            await self.send_error("Authentication required to mark notifications as read.")
            return

        notification_id = data.get("notification_id")
        success = await self.mark_notification_as_read(notification_id)

        if not success:
            await self.send_error("Failed to mark notification as read.")
            return

        updated_data = await self.get_notification_details(notification_id)
        if updated_data:
            await self.send(
                text_data=json.dumps(
                    {
                        "type": "notification_updated",
                        "notification_id": str(notification_id),
                        "is_read": updated_data["is_read"],
                        "message": updated_data["message"],
                        "timestamp": updated_data["timestamp"],
                        "user_info": updated_data.get("user"),
                        "recipient_info": updated_data.get("recipient"),
                    }
                )
            )

    async def send_error(self, message):
        """Helper to send error messages to the WebSocket client."""
        try:
            await self.send(text_data=json.dumps({"type": "error", "message": message}))
        except Exception as e:
            logger.error("Failed to send error message: %s", str(e))

    async def send_notification(self, event):
        """Sends a notification to the WebSocket client."""
        try:
            await self.send(text_data=json.dumps(event["data"]))
        except Exception as e:
            logger.error("Error sending notification: %s", str(e))

    async def handle_subscription(self, data):
        """Confirms subscription to a specific channel group."""
        requested_channel = data.get("channel")
        mail = data.get("email")

        if mail != self.user.email:
            logger.warning(
                "Unauthorized subscription attempt: %s tried subscribing as %s",
                self.user.email,
                mail,
            )
            await self.send_error("Unauthorized subscription attempt.")
            return

        await self.send(
            json.dumps(
                {
                    "type": "subscription_confirmed",
                    "channel": requested_channel,
                    "user_id": self.user.id,
                    "message": "Successfully subscribed to notifications.",
                }
            )
        )
        logger.info("User %s successfully subscribed to %s.", self.user.email, requested_channel)

    @sync_to_async
    def mark_notification_as_read(self, notification_id):
        """Marks a specific notification as read."""
        try:
            with transaction.atomic():
                notification = Notifications.objects.select_for_update().get(id=notification_id)
                if not notification.is_read:
                    notification.is_read = True
                    notification.save(update_fields=["is_read"])
                    logger.info("Notification %s marked as read.", notification_id)
                    return True
                logger.info("Notification %s was already marked as read.", notification_id)
                return False
        except Notifications.DoesNotExist:
            logger.error("Notification %s not found.", notification_id)
            return False
        except Exception as e:
            logger.exception("Error marking notification %s as read: %s", notification_id, str(e))
            return False

    @sync_to_async
    def get_notification_details(self, notification_id):
        """Fetches details for a specific notification."""
        try:
            notification = Notifications.objects.get(uid=notification_id)
            return {
                "message": notification.message,
                "is_read": notification.is_read,
                "timestamp": notification.timestamp.isoformat(),
                "user": (
                    {
                        "id": str(notification.user.uid),
                        "full_name": notification.user.get_full_name() or notification.user.username,
                    }
                    if notification.user
                    else None
                ),
                "recipient": (
                    {
                        "id": str(notification.recipient.uid),
                        "full_name": notification.recipient.get_full_name()
                        or notification.recipient.username,
                    }
                    if notification.recipient
                    else None
                ),
            }
        except Notifications.DoesNotExist:
            logger.error("Notification %s not found.", notification_id)
            return None
        except Exception as e:
            logger.exception("Error fetching notification %s: %s", notification_id, str(e))
            return None
