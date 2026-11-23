from django.urls import path
from channels.routing import URLRouter

from core.consumers import TelemetryConsumer

websocket_urlpatterns = [
    path('ws/telemetry/', TelemetryConsumer.as_asgi()),
]

application = URLRouter(websocket_urlpatterns)