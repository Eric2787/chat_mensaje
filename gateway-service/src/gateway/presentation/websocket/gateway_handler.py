import uuid

import structlog
from fastapi import WebSocket, WebSocketDisconnect

from gateway.application.use_cases.authenticate_session import AuthenticateSession
from gateway.application.use_cases.disconnect_session import DisconnectSession
from gateway.application.use_cases.send_message import SendMessage
from gateway.presentation.websocket.connection_manager import ConnectionManager
from gateway.presentation.websocket.schemas import SendMessageRequest

logger = structlog.get_logger()


class GatewayHandler:
    def __init__(
        self,
        authenticate_session: AuthenticateSession,
        disconnect_session: DisconnectSession,
        send_message: SendMessage,
        connections: ConnectionManager,
    ) -> None:
        self._authenticate_session = authenticate_session
        self._disconnect_session = disconnect_session
        self._send_message = send_message
        self._connections = connections

    async def handle(self, websocket: WebSocket) -> None:
        await websocket.accept()
        structlog.contextvars.bind_contextvars(correlation_id=str(uuid.uuid4()))
        logger.info("connection_opened")
        session = None
        try:
            data = await websocket.receive_json() #se recive el json
            token = data.get("token") if isinstance(data, dict) else None
            if not isinstance(token, str):
                logger.warning("connection_rejected", reason="invalid_auth_message")
                await websocket.close(code=1008)
                return

            #para guardar la sesion
            session = await self._authenticate_session.execute(token)
            if session is None:
                logger.warning("connection_rejected", reason="authentication_failed")
                await websocket.close(code=1008)
                return

            #pEga el folio a todas las lineas de log de esta conexion, cada conexion tiene su propio contexto asi que no se mezclan 
            structlog.contextvars.bind_contextvars(
                user_id=session.user_id, connection_id=session.connection_id #Se autentican  y se agragan al contexto 
            )

            #registro de la sesion, se guarda
            self._connections.register(
                session.user_id, session.connection_id, websocket
            )
            logger.info("session_started")
            await websocket.send_json(
                {
                    "type": "authenticated",
                    "user_id": session.user_id,
                    "connection_id": session.connection_id,
                }
            )

            while True:

                #se lanza error de mensaje mal formado
                try:
                    data = await websocket.receive_json()
                    request = SendMessageRequest.model_validate(data)
                except ValueError:
                    logger.warning("invalid_message")
                    await websocket.send_json(
                        {"type": "error", "detail": "mensaje inválido"}
                    )
                    continue

                #se acepta la respuesta
                accepted = await self._send_message.execute(
                    sender_id=session.user_id,
                    content=request.content,
                    recipient_id=request.to,
                )
                if accepted: #respuesat
                    logger.info(
                        "message_sent",
                        to=request.to,
                        broadcast=request.to is None,
                        content_length=len(request.content), #registra la longitud del mensaje 
                    )
                    await websocket.send_json(
                        {"type": "message_sent", "to": request.to}
                    )
                else: #error al mensaje incorrecto 
                    logger.warning("message_not_sent", to=request.to)
                    await websocket.send_json(
                        {"type": "error", "detail": "no se pudo enviar el mensaje"}
                    )
        except WebSocketDisconnect: #si el usuario se desconecta sin errores 
            pass
        except ValueError: #si el usuario se desconecta por error 
            logger.warning("connection_rejected", reason="invalid_json")
            await websocket.close(code=1008)
        finally:
            if session is not None: #se elimina el registro de la session 
                self._connections.unregister(session.user_id, session.connection_id)
                self._disconnect_session.execute(session.connection_id)
            logger.info("connection_closed")
            structlog.contextvars.clear_contextvars() #Se eliminan las variables del contexto al final de la conexion 