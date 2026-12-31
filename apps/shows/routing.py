from django.urls import path

from .consumers import SeatConsumer

websocket_urlpatterns = [
    path("ws/shows/<int:show_id>/seats/", SeatConsumer.as_asgi()),
]