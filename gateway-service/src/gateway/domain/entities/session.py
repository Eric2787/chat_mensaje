from dataclasses import dataclass, field
from datetime import datetime, timezone


@dataclass #Python genera solo el __init__ y los demas. Sino se tendria que declarar self.user_id = user_id a "mano"
class Session:
    user_id: str #quién es el usuario (lo devuelve el Authentication Service).
    connection_id: str #identificador de esta conexión.
    connected_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc)) #cuándo se conectó. Default_factory calcula la hora al crear la sesión