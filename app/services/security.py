import secrets
import hmac
import hashlib
import time
from datetime import datetime, timedelta
from typing import Optional, Tuple
import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError, InvalidHash

from app.config import get_settings

settings = get_settings()


class SecurityService:
    def __init__(self):
        self.password_hasher = PasswordHasher(
            time_cost=settings.PASSWORD_HASH_TIME_COST,
            memory_cost=settings.PASSWORD_HASH_MEMORY_COST,
            parallelism=settings.PASSWORD_HASH_PARALLELISM,
        )
        self._dummy_hash = self._generate_dummy_hash()
    
    def _generate_dummy_hash(self) -> str:
        return self.password_hasher.hash("dummy_password_for_timing_mitigation")
    
    def hash_password(self, password: str) -> str:
        return self.password_hasher.hash(password)
    
    def verify_password(self, password: str, password_hash: Optional[str]) -> bool:
        hash_to_verify = password_hash if password_hash else self._dummy_hash
        
        try:
            self.password_hasher.verify(hash_to_verify, password)
            return password_hash is not None
        except (VerifyMismatchError, InvalidHash):
            return False
    
    def constant_time_compare(self, a: str, b: str) -> bool:
        return hmac.compare_digest(a.encode(), b.encode())
    
    def generate_correlation_id(self) -> str:
        return secrets.token_hex(16)
    
    def generate_session_token(self) -> str:
        return secrets.token_hex(32)
    
    def generate_mfa_code(self, length: int = 6) -> str:
        return ''.join(str(secrets.randbelow(10)) for _ in range(length))
    
    def hash_mfa_code(self, code: str) -> str:
        return hashlib.sha256(code.encode()).hexdigest()
    
    def verify_mfa_code(self, code: str, code_hash: str) -> bool:
        computed_hash = self.hash_mfa_code(code)
        return self.constant_time_compare(computed_hash, code_hash)
    
    def generate_access_token(
        self,
        user_id: str,
        email: str,
        organization_id: Optional[str] = None,
        expires_in_minutes: Optional[int] = None,
    ) -> Tuple[str, int]:
        expiry = expires_in_minutes or settings.JWT_EXPIRY_MINUTES
        exp = datetime.utcnow() + timedelta(minutes=expiry)
        
        payload = {
            "sub": user_id,
            "email": email,
            "org_id": organization_id,
            "iat": datetime.utcnow(),
            "exp": exp,
            "type": "access",
        }
        
        token = jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.JWT_ALGORITHM)
        return token, expiry * 60
    
    def generate_refresh_token(self, user_id: str) -> str:
        exp = datetime.utcnow() + timedelta(days=30)
        
        payload = {
            "sub": user_id,
            "iat": datetime.utcnow(),
            "exp": exp,
            "type": "refresh",
            "jti": secrets.token_hex(16),
        }
        
        return jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.JWT_ALGORITHM)
    
    def add_timing_noise(self, min_ms: int = 50, max_ms: int = 150):
        delay = secrets.randbelow(max_ms - min_ms) + min_ms
        time.sleep(delay / 1000.0)


security_service = SecurityService()
