import json
from typing import Optional

from channels.consumer import AsyncConsumer
from channels.db import database_sync_to_async


class ChatConsumer(AsyncConsumer):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.user: Optional['User'] = None
        self.chat_room = None

    async def websocket_connect(self, event):
        self.user = self.scope['user']
        self.chat_room = f'user_chatroom_{self.user.id}'

        await self.channel_layer.group_add(
            self.chat_room,
            self.channel_name
        )
        await self.send({
            'type': 'websocket.accept'
        })

    async def websocket_receive(self, event):
        received_data = json.loads(event['text'])
        msg_type = received_data.get('type', 'chat_message')
        username = received_data.get('username')

        if msg_type == 'typing':
            other_user = await self.get_user_object(username)
            if other_user:
                other_user_chat_room = f'user_chatroom_{other_user.id}'
                await self.channel_layer.group_send(
                    other_user_chat_room,
                    {
                        'type': 'typing_indicator',
                        'sender_username': self.user.username,
                        'is_typing': received_data.get('is_typing', False)
                    }
                )
            return

        if msg_type == 'read_receipt':
            message_id = received_data.get('message_id')
            await self.mark_message_as_viewed(message_id)
            return

        message_text = received_data.get('message')
        other_user = await self.get_user_object(username)
        if not other_user:
            return False
            
        # Only allow messaging if following
        is_following = await self.is_following_user(other_user)
        if not is_following:
            return False

        other_user_chat_room = f'user_chatroom_{other_user.id}'

        if not message_text:
            return False

        # Priority detection
        priority = 'normal'
        important_keywords = ['urgent', 'important', 'asap', 'deadline', 'emergency', 'attention']
        if any(word in message_text.lower() for word in important_keywords):
            priority = 'important'

        # Pin suggestion (dates, times)
        import re
        suggest_pin = False
        date_pattern = r'\b(\d{1,2}/\d{1,2}/\d{2,4}|tomorrow|today|monday|tuesday|wednesday|thursday|friday|saturday|sunday|january|february|march|april|may|june|july|august|september|october|november|december)\b'
        if re.search(date_pattern, message_text.lower()):
            suggest_pin = True

        message = await self.create_chat_message(message_text, other_user, priority, suggest_pin)

        response = {
            'type': 'chat_message',
            'message': message.message,
            'id': message.id,
            'priority': message.priority,
            'suggest_pin': message.suggest_pin,
            'is_pinned': message.is_pinned,
            'sender': {
                'username': message.sender.username,
                'fullname': message.sender.full_name or message.sender.username,
                'avatar': message.sender.profile_picture.url,
                'id': message.sender.id
            },
            'receiver': {
                'username': message.receiver.username,
                'fullname': message.receiver.full_name or message.receiver.username,
                'avatar': message.receiver.profile_picture.url,
                'id': message.receiver.id
            },
            'timestamp': message.timestamp.strftime('%Y-%m-%dT%H:%M:%S.%f%z')
        }

        await self.channel_layer.group_send(
            other_user_chat_room,
            {
                'type': 'chat_message_event',
                'text': json.dumps(response)
            }
        )

        await self.channel_layer.group_send(
            self.chat_room,
            {
                'type': 'chat_message_event',
                'text': json.dumps(response)
            }
        )

    async def websocket_disconnect(self, event):
        await self.channel_layer.group_discard(
            self.chat_room,
            self.channel_name
        )

    async def chat_message_event(self, event):
        response = json.loads(event['text'])
        if response['sender']['id'] == self.user.id:
            response['is_sender'] = True
        else:
            response['is_sender'] = False

        await self.send({
            'type': 'websocket.send',
            'text': json.dumps(response)
        })

    async def typing_indicator(self, event):
        await self.send({
            'type': 'websocket.send',
            'text': json.dumps({
                'type': 'typing',
                'sender_username': event['sender_username'],
                'is_typing': event['is_typing']
            })
        })

    @database_sync_to_async
    def get_user_object(self, username: str):
        from Users.models import User
        qs = User.objects.filter(username=username)
        if qs.exists():
            obj = qs.first()
        else:
            obj = None
        return obj

    @database_sync_to_async
    def create_chat_message(self, message: str, other_user: 'Users.User', priority: str, suggest_pin: bool):
        from .models import Message
        from Notifications.models import Notification
        obj = Message.objects.create(
            message=message,
            sender=self.user,
            receiver=other_user,
            priority=priority,
            suggest_pin=suggest_pin
        )
        
        # Smart Notifications: Only for important messages
        if priority == 'important':
            Notification.create_notification(
                recipient=other_user,
                notification_type='message',
                content=f'New important message from @{self.user.username}',
                arg_value=self.user.username
            )
            
        return obj

    @database_sync_to_async
    def mark_message_as_viewed(self, message_id):
        from .models import Message
        Message.objects.filter(id=message_id, receiver=self.user).update(viewed=True)

    @database_sync_to_async
    def is_following_user(self, other_user):
        from Users.models import Follow
        return Follow.objects.filter(follower=self.user, followee=other_user).exists()
