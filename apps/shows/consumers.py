
from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncJsonWebsocketConsumer
from django.db.models import Q

from .models import Show


class SeatConsumer(AsyncJsonWebsocketConsumer):

    async def connect(self):
        self.show_id = self.scope["url_route"]["kwargs"]["show_id"]

        print("CONNECTING SHOW:", self.show_id)

        if not await self.show_is_public():
            print("SHOW IS NOT PUBLIC")
            await self.close()
            return

        self.group_name = f"show_{self.show_id}"

        await self.channel_layer.group_add(
            self.group_name,
            self.channel_name
        )

        print("JOINED GROUP:", self.group_name)

        await self.accept()

        print("WEBSOCKET ACCEPTED")

    async def disconnect(self, code):
        print("WEBSOCKET DISCONNECTED:", code)

        if hasattr(self, "group_name"):
            await self.channel_layer.group_discard(
                self.group_name,
                self.channel_name
            )

    async def receive_json(self, content, **kwargs):
        pass

    async def seat_update(self, event):
        print("========== SEAT UPDATE RECEIVED ==========")
        print("EVENT:", event)

        await self.send_json({
        "type": "seats",
        "seats": event["seats"]
    })

    print("========== MESSAGE SENT TO CLIENT ==========")

    @database_sync_to_async
    def show_is_public(self):
        visible = Q(movie__is_active=True) | Q(event__is_published=True)

        return Show.objects.filter(
            visible,
            pk=self.show_id,
            is_active=True
        ).exists()
