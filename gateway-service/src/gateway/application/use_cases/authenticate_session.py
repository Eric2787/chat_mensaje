import uuid

from gateway.domain.entities.session import Session
from gateway.domain.ports.authentication_service import AuthenticationService
from gateway.domain.ports.session_repository import SessionRepository


class AuthenticateSession:
    #el constructor recibe los dos puertos (los contratos, no las implementaciones) y los guarda, es la inteccion de dependencias. 
    def __init__(     
        self,
        auth_service: AuthenticationService,
        session_repository: SessionRepository,
    ) -> None:
        self._auth_service = auth_service
        self._session_repository = session_repository

    #El procedimiento. Los casos de uso suelen tener un solo método público.
    async def execute(self, token: str) -> Session | None:  
        user_id = await self._auth_service.validate_token(token) #pregunta quién es el dueño del token, await es obligatorio porque el método es async.
        
        #token inválido, no se crea nada.
        if user_id is None: 
            return None

        #uuid.uuid4() genera un identificador único y aleatorio para esta conexión.
        session = Session(user_id=user_id, connection_id=str(uuid.uuid4()))
        self._session_repository.save(session)
        return session #anota la sesión y la devuelve.