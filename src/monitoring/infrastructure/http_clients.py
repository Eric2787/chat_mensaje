import logging
import time
import httpx
logger = logging.getLogger(__name__)

class HttpxHealthCheckClient:
    """Adaptador HTTPX para contratos GET /health externos."""
    def __init__(self, client: httpx.AsyncClient) -> None:
        self.client = client
    async def check(self, url: str) -> tuple[bool, int | None, str | None]:
        started = time.perf_counter()
        try:
            response = await self.client.get(url)
            latency = round((time.perf_counter() - started) * 1000)
            if response.status_code == 200:
                return True, latency, None
            return False, latency, f"http_{response.status_code}"
        except httpx.TimeoutException:
            return False, None, "timeout"
        except httpx.HTTPError as exc:
            return False, None, type(exc).__name__

class HttpxAuditPublisher:
    """Publica el contrato acordado; no implementa Audit Service."""
    def __init__(self, client: httpx.AsyncClient, base_url: str, token: str) -> None:
        self.client = client
        self.url = base_url.rstrip("/") + "/api/v1/events"
        self.token = token
    async def publish(self, event: dict) -> None:
        try:
            response = await self.client.post(self.url, json=event,
                headers={"Authorization": f"Bearer {self.token}"})
            response.raise_for_status()
        except httpx.HTTPError as exc:
            logger.error("audit_publish_failed", extra={"error_type": type(exc).__name__, "event_type": event.get("event_type")})
