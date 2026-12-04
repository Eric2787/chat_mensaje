import logging, oracledb, structlog
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from encryption_service.application.use_cases import EncryptUseCase, DecryptUseCase
from encryption_service.config import Settings
from encryption_service.domain.exceptions import EncryptionError, InvalidCiphertextError, PayloadTooLargeError
from encryption_service.infrastructure.aes_gcm import Aes256GcmCipher
from encryption_service.infrastructure.external_key_provider import ExternalKeyProvider
from encryption_service.infrastructure.oracle_repository import OracleOperationRepository
from encryption_service.presentation.api import router
settings=Settings(); logging.basicConfig(level=settings.log_level)
structlog.configure(processors=[structlog.processors.TimeStamper(fmt="iso"),structlog.processors.JSONRenderer()])
app=FastAPI(title="Encryption Service",version="1.0.0",docs_url=None if settings.app_env=="production" else "/docs")
pool=oracledb.create_pool(user=settings.oracle_user,password=settings.oracle_password,dsn=settings.oracle_dsn,min=1,max=8,increment=1)
repo=OracleOperationRepository(pool); keys=ExternalKeyProvider(); cipher=Aes256GcmCipher()
app.state.encrypt=EncryptUseCase(keys,repo,cipher,settings.max_payload_bytes)
app.state.decrypt=DecryptUseCase(keys,repo,cipher,settings.max_payload_bytes)
app.include_router(router)
@app.exception_handler(EncryptionError)
async def encryption_error(request: Request, exc: EncryptionError):
    correlation=request.headers.get("x-correlation-id","unknown")
    status=413 if isinstance(exc,PayloadTooLargeError) else 422 if isinstance(exc,InvalidCiphertextError) else 503
    structlog.get_logger().warning("encryption_request_failed",code=type(exc).__name__,correlation_id=correlation)
    return JSONResponse(status_code=status,content={"code":type(exc).__name__,"message":str(exc),"correlation_id":correlation})
