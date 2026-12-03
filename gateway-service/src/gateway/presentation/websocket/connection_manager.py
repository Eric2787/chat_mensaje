from typing import Protocol

from gateway.domain.entities.message import Message
from gateway.domain.ports.message_delivery import MessageDelivery

#El manager no depende del FastAPI sino que "le sirve cualquiera que tenga send_json"
class JsonSender(Protocol):
    async def send_json(self, data: dict[str, str]) -> None: ...


class ConnectionManager(MessageDelivery):
    def __init__(self) -> None:
        # user_id -> {connection_id -> socket}
        self._connections: dict[str, dict[str, JsonSender]] = {}

    #Se llama cuando entre alguien 
    def register(
        self, user_id: str, connection_id: str, websocket: JsonSender
    ) -> None:
        self._connections.setdefault(user_id, {})[connection_id] = websocket

    #Se llama cuando slae alguien
    def unregister(self, user_id: str, connection_id: str) -> None:
        user_connections = self._connections.get(user_id)
        if user_connections is None:
            return
        user_connections.pop(connection_id, None)
        if not user_connections:
            del self._connections[user_id]

    def is_connected(self, user_id: str) -> bool:
        return user_id in self._connections

    async def deliver_to_user(self, user_id: str, message: Message) -> int:
        return await self._send_to([user_id], message)

    async def broadcast(self, message: Message) -> int:
        targets = [uid for uid in self._connections if uid != message.sender_id]
        return await self._send_to(targets, message)

    async def _send_to(self, user_ids: list[str], message: Message) -> int:
        payload = {
            "type": "message",
            "from": message.sender_id,
            "content": message.content,
        }
        delivered = 0
        for user_id in user_ids:

            #En list se copia el diccionario antres de recorrerlo por que se modifica
            for connection_id, websocket in list(
                self._connections.get(user_id, {}).items()
            ):
                try:
                    await websocket.send_json(payload)
                    delivered += 1
                except Exception: #Si un socket esta roto, se quita y se sigue con el siguiente
                    self.unregister(user_id, connection_id)
        return delivered #Devuelve las entregas que hizo 