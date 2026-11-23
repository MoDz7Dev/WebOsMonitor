"""
Consumers de WebSocket para telemetría en tiempo real.

TelemetryConsumer transmite métricas del sistema (CPU, RAM, red, procesos)
en formato JSON cada 1 segundo a todos los clientes conectados al grupo
'telemetry_room'.
"""

import asyncio
import json

from channels.generic.websocket import AsyncWebsocketConsumer

from core.telemetry import get_full_telemetry


class TelemetryConsumer(AsyncWebsocketConsumer):
    """
    Consumer WebSocket que envía telemetría del sistema cada segundo.

    Al conectarse, el cliente se une al grupo 'telemetry_room' y se inicia
    un bucle asíncrono que obtiene y envía las métricas cada 1 segundo.
    """

    group_name = 'telemetry_room'

    async def connect(self):
        # Unirse al grupo de telemetría
        await self.channel_layer.group_add(
            self.group_name,
            self.channel_name,
        )
        await self.accept()
        # Iniciar bucle de envío de telemetría cada segundo
        self._telemetry_task = asyncio.create_task(self._telemetry_loop())

    async def disconnect(self, close_code):
        # Detener bucle de telemetría
        if hasattr(self, '_telemetry_task'):
            self._telemetry_task.cancel()
        # Salir del grupo
        await self.channel_layer.group_discard(
            self.group_name,
            self.channel_name,
        )

    async def receive(self, text_data):
        """
        Recibe mensajes del cliente (opcional). Se mantiene por si se
        quiere implementar control (start/stop, filtros, etc.) en el futuro.
        """
        try:
            data = json.loads(text_data)
            # Echo de control básico (reservado para futura expansión)
            await self.send(text_data=json.dumps({
                'type': 'ack',
                'received': data,
            }))
        except (json.JSONDecodeError, TypeError):
            await self.send(text_data=json.dumps({
                'type': 'error',
                'message': 'Invalid JSON',
            }))

    async def _telemetry_loop(self):
        """
        Bucle interno que obtiene telemetría y la envía por WebSocket
        cada 1 segundo hasta que se cancela la tarea.
        """
        try:
            while True:
                telemetry = get_full_telemetry()
                await self.send(text_data=json.dumps(telemetry))
                await asyncio.sleep(1)
        except asyncio.CancelledError:
            # Tarea cancelada al desconectar
            pass
        except Exception:
            # Evitar que el consumer muera silenciosamente
            pass