import httpx
import structlog

from gateway.domain.entities.message import Message
from gateway.domain.ports.message_service import MessageService

logger = structlog.get_logger()


class MessageClient(MessageService):
    def __init__(self, client: httpx.AsyncClient) -> None:
        self._client = client

    async def send(self, message: Message) -> bool:
        try:
            response = await self._client.post(
                "/messages",
                json={
                    "sender_id": message.sender_id,
                    "recipient_id": message.recipient_id,
                    "content": message.content,
                },
            )
        except httpx.HTTPError as error:
            logger.error("message_service_unreachable", error=type(error).__name__)
            return False

        accepted = response.status_code in (200, 201)
        if not accepted:
            logger.error("message_service_rejected", status_code=response.status_code)
        return accepted