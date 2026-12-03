"""Argon2id, RS256 JWT, JWKS and opaque refresh tokens."""
from __future__ import annotations
from datetime import datetime,timedelta,timezone
import base64,hashlib,hmac,secrets
from pathlib import Path
from uuid import UUID,uuid4
from app.application.ports import PasswordHasher,TokenService,Clock
class SystemClock(Clock):
 def now(self): return datetime.now(timezone.utc)
class Argon2Hasher(PasswordHasher):
 def __init__(self):
  from argon2 import PasswordHasher as PH,Type
  self.inner=PH(time_cost=3,memory_cost=65536,parallelism=4,hash_len=32,salt_len=16,type=Type.ID)
 def hash(self,password): return self.inner.hash(password)
 def verify(self,hashed,password):
  from argon2.exceptions import VerificationError
  try: return self.inner.verify(hashed,password)
  except VerificationError: return False
 def needs_rehash(self,hashed): return self.inner.check_needs_rehash(hashed)
class RS256TokenService(TokenService):
 def __init__(self,private_path,public_path,issuer,audience,kid,hmac_secret,access_minutes=15):
  self.private=Path(private_path).read_text(); self.public=Path(public_path).read_text(); self.issuer=issuer; self.audience=audience; self.kid=kid; self.secret=hmac_secret.encode(); self.minutes=access_minutes
 def issue_access(self,user_id,session_id,roles,now):
  import jwt
  ttl=self.minutes*60; payload={'sub':str(user_id),'jti':str(uuid4()),'sid':str(session_id),'roles':roles,'iat':now,'nbf':now,'exp':now+timedelta(seconds=ttl),'iss':self.issuer,'aud':self.audience}
  return jwt.encode(payload,self.private,algorithm='RS256',headers={'kid':self.kid,'typ':'JWT'}),ttl
 def decode_access(self,token):
  import jwt
  return jwt.decode(token,self.public,algorithms=['RS256'],issuer=self.issuer,audience=self.audience,options={'require':['sub','jti','sid','roles','iat','nbf','exp','iss','aud']})
 def new_refresh(self,session_id):
  raw=f'{session_id}.{secrets.token_urlsafe(48)}'; return raw,self.hash_refresh(raw),uuid4()
 def hash_refresh(self,token): return hmac.new(self.secret,token.encode(),hashlib.sha256).hexdigest()
 def jwks(self):
  from cryptography.hazmat.primitives import serialization
  key=serialization.load_pem_public_key(self.public.encode()); nums=key.public_numbers()
  enc=lambda n: base64.urlsafe_b64encode(n.to_bytes((n.bit_length()+7)//8,'big')).rstrip(b'=').decode()
  return {'keys':[{'kty':'RSA','use':'sig','alg':'RS256','kid':self.kid,'n':enc(nums.n),'e':enc(nums.e)}]}
