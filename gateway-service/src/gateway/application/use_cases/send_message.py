from gateway.domain.entities.message import Message
from gateway.domain.ports.message_delivery import MessageDelivery
from gateway.domain.ports.message_service import MessageService


class SendMessage:
    def __init__(
        self,
        message_service: MessageService,
        delivery: MessageDelivery,
    ) -> None:
        self._message_service = message_service
        self._delivery = delivery

    #Guarda el mensaje 
    async def execute(
        self, sender_id: str, content: str, recipient_id: str | None
    ) -> bool:
        message = Message( #envia el mensaje
            sender_id=sender_id, recipient_id=recipient_id, content=content  
        )

        #Busaca la sesion autenticada no el cliente
        accepted = await self._message_service.send(message)
        if not accepted:
            return False

        if recipient_id is None:
            await self._delivery.broadcast(message)
        else:
            await self._delivery.deliver_to_user(recipient_id, message)
        return True