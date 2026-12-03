import uuid
from contextlib import asynccontextmanager
from fastapi import FastAPI,Request,Response,status
import structlog
from application.use_cases import GetAuditEvent,RecordAuditEvent,SearchAuditEvents
from config.settings import get_settings
from infrastructure.logging import configure_logging
from infrastructure.oracle import OraclePool
from infrastructure.repositories import OracleAuditRepository
from presentation.errors import install_error_handlers
from presentation.routes import build_router
from presentation.security import Security
settings=get_settings(); configure_logging(settings.log_level); log=structlog.get_logger()
pool=OraclePool(settings)
@asynccontextmanager
async def lifespan(app):
    await pool.open(); log.info("service_started",service=settings.service_name)
    yield
    await pool.close(); log.info("service_stopped",service=settings.service_name)
app=FastAPI(title="Audit Service",version="1.0.0",lifespan=lifespan)
@app.middleware("http")
async def request_context(request:Request,call_next):
    request.state.request_id=request.headers.get("X-Request-Id",str(uuid.uuid4()))
    structlog.contextvars.bind_contextvars(request_id=request.state.request_id,path=request.url.path,method=request.method)
    try: response=await call_next(request); response.headers["X-Request-Id"]=request.state.request_id; return response
    finally: structlog.contextvars.clear_contextvars()
repo=OracleAuditRepository(lambda:None)
# The proxy is assigned after startup; repository always dereferences the current pool.
class PoolProxy:
    def acquire(self): return pool.pool.acquire()
repo.pool=PoolProxy()
security=Security(settings)
app.include_router(build_router(RecordAuditEvent(repo,settings.max_metadata_bytes),GetAuditEvent(repo),SearchAuditEvents(repo),security))
install_error_handlers(app)
@app.get("/health/live",tags=["health"])
async def live(): return {"status":"UP"}
@app.get("/health/ready",tags=["health"])
async def ready(response:Response):
    ok=pool.pool is not None and await repo.ping()
    if not ok: response.status_code=status.HTTP_503_SERVICE_UNAVAILABLE
    return {"status":"UP" if ok else "DOWN"}
