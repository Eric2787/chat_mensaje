"""FastAPI routes and dependency-based authorization."""
from datetime import timezone
from uuid import UUID
from fastapi import APIRouter,Depends,Header,Request,status
from app.domain.models import RoleName,UserStatus,AuthorizationError
from .schemas import *

def cid(request): return request.state.correlation_id
def auth_claims(request:Request,authorization:str=Header(...)):
 if not authorization.startswith('Bearer '): raise AuthorizationError('Bearer token required')
 return request.app.state.tokens.decode_access(authorization[7:])
def admin_claims(claims=Depends(auth_claims)):
 if 'ADMIN' not in claims.get('roles',[]): raise AuthorizationError('Administrator role required')
 return claims
def user_json(u): return {'user_id':str(u.user_id),'username':u.username,'email':u.email,'status':u.status.value,'roles':sorted(r.value for r in u.roles),'created_at':u.created_at}
def build_router():
 r=APIRouter()
 @r.post('/api/v1/auth/register',status_code=201)
 def register(b:RegisterRequest,request:Request): return user_json(request.app.state.auth.register(b.username,b.email,b.password,b.password_confirmation,cid(request)))
 @r.post('/api/v1/auth/login')
 def login(b:LoginRequest,request:Request): return request.app.state.auth.login(b.identifier,b.password,cid(request),request.client.host if request.client else None,request.headers.get('user-agent'))
 @r.post('/api/v1/auth/refresh')
 def refresh(b:RefreshRequest,request:Request): return request.app.state.auth.refresh(b.refresh_token,cid(request))
 @r.post('/api/v1/auth/logout',status_code=204)
 def logout(request:Request,c=Depends(auth_claims)): request.app.state.auth.logout(UUID(c['sub']),UUID(c['sid']),cid(request))
 @r.post('/api/v1/auth/logout-all')
 def logout_all(request:Request,c=Depends(auth_claims)): return {'revoked_sessions':request.app.state.auth.logout_all(UUID(c['sub']),cid(request))}
 @r.get('/api/v1/auth/me')
 def me(request:Request,c=Depends(auth_claims)): return user_json(request.app.state.auth.me(UUID(c['sub'])))|{'session_id':c['sid']}
 @r.post('/api/v1/auth/change-password')
 def change(b:ChangePasswordRequest,request:Request,c=Depends(auth_claims)): return {'message':'La contraseña fue actualizada.','revoked_sessions':request.app.state.auth.change_password(UUID(c['sub']),b.current_password,b.new_password,b.new_password_confirmation,cid(request))}
 @r.post('/api/v1/auth/password-reset/request',status_code=202)
 def reset_request(b:ResetRequest): return {'message':'Si la cuenta existe y puede recuperarse, se generaron instrucciones de restablecimiento.'}
 @r.post('/api/v1/auth/password-reset/confirm',status_code=501)
 def reset_confirm(b:ResetConfirm): return {'error':{'code':'DELIVERY_CHANNEL_NOT_CONFIGURED','message':'El canal de recuperación simulado no está habilitado.'}}
 @r.get('/api/v1/auth/sessions')
 def sessions(request:Request,c=Depends(auth_claims)): return {'items':[{'session_id':str(s.session_id),'current':str(s.session_id)==c['sid'],'issued_at':s.issued_at,'expires_at':s.expires_at,'revoked_at':s.revoked_at,'ip_address':s.ip_address,'user_agent':s.user_agent} for s in request.app.state.auth.sessions(UUID(c['sub']))]}
 @r.delete('/api/v1/auth/sessions/{session_id}',status_code=204)
 def revoke(session_id:UUID,request:Request,c=Depends(auth_claims)): request.app.state.auth.revoke_session(UUID(c['sub']),session_id,cid(request))
 @r.get('/api/v1/admin/users')
 def users(request:Request,page:int=1,page_size:int=20,c=Depends(admin_claims)):
  items,total=request.app.state.admin.list_users(page,min(page_size,100)); return {'items':[user_json(x) for x in items],'page':page,'page_size':page_size,'total':total}
 @r.get('/api/v1/admin/users/{user_id}')
 def get_user(user_id:UUID,request:Request,c=Depends(admin_claims)): return user_json(request.app.state.admin.get_user(user_id))
 @r.patch('/api/v1/admin/users/{user_id}/status')
 def set_status(user_id:UUID,b:StatusRequest,request:Request,c=Depends(admin_claims)): return user_json(request.app.state.admin.status(UUID(c['sub']),user_id,UserStatus(b.status),b.reason,cid(request)))
 @r.post('/api/v1/admin/users/{user_id}/roles',status_code=201)
 def add_role(user_id:UUID,b:RoleRequest,request:Request,c=Depends(admin_claims)): return user_json(request.app.state.admin.add_role(user_id,RoleName(b.role_name),cid(request)))
 @r.delete('/api/v1/admin/users/{user_id}/roles/{role_name}',status_code=204)
 def remove_role(user_id:UUID,role_name:RoleName,request:Request,c=Depends(admin_claims)): request.app.state.admin.remove_role(user_id,role_name,cid(request))
 @r.get('/api/v1/admin/auth-events')
 def events(request:Request,page:int=1,page_size:int=50,c=Depends(admin_claims)):
  items,total=request.app.state.admin.events(page,min(page_size,100)); return {'items':[{'event_type':e.event_type,'result':e.result,'occurred_at':e.occurred_at,'correlation_id':e.correlation_id,'user_id':str(e.user_id) if e.user_id else None,'session_id':str(e.session_id) if e.session_id else None,'ip_address':e.ip_address,'failure_code':e.failure_code} for e in items],'total':total}
 @r.get('/health/live')
 def live(): return {'status':'alive','service':'authentication-service'}
 @r.get('/health/ready')
 def ready(request:Request): return {'status':'ready' if request.app.state.pool.ping() else 'not-ready','checks':{'database':'up','signing_key':'loaded'}}
 @r.get('/.well-known/jwks.json')
 def jwks(request:Request): return request.app.state.tokens.jwks()
 return r
