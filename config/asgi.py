import os

from django.core.asgi import get_asgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

# Start Django first, so the models can be imported safely below.
django_asgi_app = get_asgi_application()

from channels.routing import ProtocolTypeRouter, URLRouter  # noqa: E402
from channels.security.websocket import AllowedHostsOriginValidator  # noqa: E402

from apps.shows.routing import websocket_urlpatterns  # noqa: E402

application = ProtocolTypeRouter({
    "http": django_asgi_app,  # normal pages and APIs
    # websocket: only accept browsers coming from our own site
    "websocket": AllowedHostsOriginValidator(URLRouter(websocket_urlpatterns)),
})