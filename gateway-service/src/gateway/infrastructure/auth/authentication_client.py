import httpx
import structlog

from gateway.domain.ports.authentication_service import AuthenticationService

"""
auth_service_unreachable	No hay red, el servicio está apagado o tardó más de 3 s
auth_token_rejected     	El servicio respondió y dijo que el token no sirve (401/403)
auth_service_error	        El servicio respondió con un error propio (por ejemplo 500)
auth_service_bad_response	Respondió algo que no es el JSON esperado
"""

logger = structlog.get_logger()


class AuthenticationClient(AuthenticationService):
    def __init__(self, client: httpx.AsyncClient) -> None:
        self._client = client

    async def validate_token(self, token: str) -> str | None:
        try:
            response = await self._client.post("/validate", json={"token": token}) #manda el token al servicio, solo se pone la ruta
        except httpx.HTTPError as error: #Si wl servicio esta caido, tarda o no hay red, el gateway rechaza en lugar de caerse 
            logger.error("auth_service_unreachable", error=type(error).__name__)
            return None

        
        if response.status_code in (401, 403):
            logger.warning("auth_token_rejected", status_code=response.status_code)
            return None

        #cualquier cosa distinta de exito se trata cono token invalido 
        if response.status_code != 200:
            logger.error("auth_service_error", status_code=response.status_code)
            return None

        try:
            data = response.json()
        except ValueError:
            logger.error("auth_service_bad_response")
            return None

        #verifica que la respusta realmente sea un json
        user_id = data.get("user_id") if isinstance(data, dict) else None
        if not isinstance(user_id, str):
            logger.error("auth_service_bad_response")
            return None
        return user_id