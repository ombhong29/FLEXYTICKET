
import os
import asyncio
import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

from channels.layers import get_channel_layer


async def test_channel():
    layer = get_channel_layer()

    channel = await layer.new_channel("debug")

    await layer.send(
        channel,
        {
            "type": "debug.message",
            "text": "Hello from Redis Channel Layer"
        }
    )

    message = await asyncio.wait_for(
        layer.receive(channel),
        timeout=10
    )

    print("MESSAGE RECEIVED:", message)


asyncio.run(test_channel())
