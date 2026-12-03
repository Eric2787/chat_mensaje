import hashlib,hmac,time
from dataclasses import dataclass
from fastapi import Header
from config.settings import Settings
@dataclass(frozen=True,slots=True)
class Principal: id:str; roles:frozenset[str]
class Unauthorized(Exception): pass
class Forbidden(Exception): pass
class Security:
    def __init__(self,settings:Settings): self.s=settings
    async def ingestion(self,x_audit_api_key:str=Header(...)):
        if not hmac.compare_digest(x_audit_api_key,self.s.ingest_api_key.get_secret_value()): raise Unauthorized("invalid service credential")
    async def reader(self,x_principal_id:str=Header(...),x_roles:str=Header(...),x_request_timestamp:str=Header(...),x_gateway_signature:str=Header(...)):
        try: ts=int(x_request_timestamp)
        except ValueError as ex: raise Unauthorized("invalid timestamp") from ex
        if abs(int(time.time())-ts)>self.s.signature_tolerance_seconds: raise Unauthorized("expired gateway assertion")
        payload=f"{x_principal_id}\n{x_roles}\n{x_request_timestamp}".encode()
        expected=hmac.new(self.s.gateway_hmac_secret.get_secret_value().encode(),payload,hashlib.sha256).hexdigest()
        if not hmac.compare_digest(expected,x_gateway_signature): raise Unauthorized("invalid gateway assertion")
        roles=frozenset(r.strip() for r in x_roles.split(",") if r.strip())
        if not roles.intersection({"audit_reader","audit_admin"}): raise Forbidden("audit_reader role required")
        return Principal(x_principal_id,roles)
