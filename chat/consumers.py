
import json

from channels.generic.websocket import AsyncWebsocketConsumer
from channels.db import database_sync_to_async
from django.contrib.auth.models import User

from .models import Message


class ChatConsumer(AsyncWebsocketConsumer):

    async def connect(self):
        self.user = self.scope["user"]

        if not self.user.is_authenticated:
            await self.close()
            return

        self.other_user_id = self.scope["url_route"]["kwargs"]["user_id"]
        self.other_user = await self.get_user(self.other_user_id)

        if not self.other_user or self.other_user == self.user:
            await self.close()
            return

        self.room_group_name = (
            f"chat_{min(self.user.id, self.other_user.id)}_"
            f"{max(self.user.id, self.other_user.id)}"
        )

        await self.channel_layer.group_add(
            self.room_group_name,
            self.channel_name
        )

        await self.accept()

        # Mark existing received messages as read
        updated_count = await self.mark_messages_as_read()

        # Notify sender only if messages were actually marked as read
        if updated_count > 0:
            await self.send_read_receipt()

    async def disconnect(self, close_code):
        if hasattr(self, "room_group_name"):
            await self.channel_layer.group_discard(
                self.room_group_name,
                self.channel_name
            )

    async def receive(self, text_data):
        try:
            data = json.loads(text_data)
        except json.JSONDecodeError:
            return

        # Handle read notification
        if data.get("action") == "read":

            updated_count = await self.mark_messages_as_read()

            if updated_count > 0:
                await self.send_read_receipt()

            return

        # Handle normal message
        message_text = data.get("message", "").strip()

        if not message_text:
            return

        await self.save_message(message_text)

        await self.channel_layer.group_send(
            self.room_group_name,
            {
                "type": "chat_message",
                "message": message_text,
                "sender": self.user.username
            }
        )

    async def send_read_receipt(self):
        await self.channel_layer.group_send(
            self.room_group_name,
            {
                "type": "read_receipt",
                "reader_id": self.user.id
            }
        )

    async def chat_message(self, event):
        await self.send(text_data=json.dumps({
            "message": event["message"],
            "sender": event["sender"]
        }))

    async def read_receipt(self, event):
        await self.send(text_data=json.dumps({
            "type": "read_receipt",
            "reader_id": event["reader_id"]
        }))

    @database_sync_to_async
    def get_user(self, user_id):
        return User.objects.filter(id=user_id).first()

    @database_sync_to_async
    def save_message(self, message_text):
        Message.objects.create(
            sender=self.user,
            receiver=self.other_user,
            message=message_text
        )

    @database_sync_to_async
    def mark_messages_as_read(self):
        return Message.objects.filter(
            sender=self.other_user,
            receiver=self.user,
            is_read=False
        ).update(is_read=True)
