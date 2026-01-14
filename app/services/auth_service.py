import uuid
import ipaddress
from datetime import datetime, timedelta
from typing import Optional, Union
from dataclasses import dataclass
from sqlalchemy import select, and_
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import User, LoginAttempt, UserStatus
from app.models.organization import Organization, AuthMode
from app.models.mfa import MFADevice, MFAChallenge, MFAEnrollmentSession
from app.services.security import security_service
from app.services.context_inference import (
    context_inference_service,
    AuthContext,
    ContextType,
)
from app.services.mfa_service import mfa_service
from app.config import get_settings
from app.logger import get_logger
from app.metrics import metrics

settings = get_settings()
logger = get_logger(__name__)


@dataclass
class LoginMetadata:
    client_ip: Optional[str] = None
    user_agent: Optional[str] = None
    mfa_code: Optional[str] = None
    selected_org_id: Optional[str] = None
    session_token: Optional[str] = None


class AuthResult:
    pass


@dataclass
class SuccessResult(AuthResult):
    user: User
    access_token: str
    refresh_token: str
    expires_in: int
    organization_id: Optional[str] = None


@dataclass
class MFAChallengeResult(AuthResult):
    challenge: MFAChallenge
    device: MFADevice


@dataclass 
class SSORedirectResult(AuthResult):
    redirect_url: str
    provider: str
    organization: Organization


@dataclass
class OrgSelectionResult(AuthResult):
    organizations: list
    session_token: str


@dataclass
class MFAEnrollmentResult(AuthResult):
    enrollment_url: str
    session_token: str


@dataclass
class FailureResult(AuthResult):
    code: str
    message: str
    retry_after: Optional[int] = None


class AuthService:
    INVALID_CREDENTIALS_MSG = "The credentials provided are invalid."
    RATE_LIMITED_MSG = "Too many login attempts. Please try again later."
    IP_RESTRICTED_MSG = "Access from your location is not permitted."
    SERVICE_UNAVAILABLE_MSG = "Authentication service is temporarily unavailable."
    SESSION_EXPIRED_MSG = "Your session has expired. Please start over."
    
    async def authenticate(
        self,
        db: AsyncSession,
        identifier: str,
        secret: str,
        metadata: Optional[LoginMetadata] = None,
        correlation_id: Optional[str] = None,
    ) -> AuthResult:
        metadata = metadata or LoginMetadata()
        correlation_id = correlation_id or security_service.generate_correlation_id()
        
        if metadata.session_token:
            return await self._continue_mfa_flow(
                db, metadata.session_token, secret, correlation_id
            )
        
        if await self._is_rate_limited(db, identifier, metadata.client_ip):
            lockout_remaining = await self._get_lockout_remaining(db, identifier)
            return FailureResult(
                code="RATE_LIMITED",
                message=self.RATE_LIMITED_MSG,
                retry_after=lockout_remaining,
            )
        
        context = await context_inference_service.infer_context(
            db, identifier, metadata.selected_org_id
        )
        
        if context.requires_org_selection:
            return await self._handle_org_selection(db, context, identifier, secret)
        
        if context.is_b2b and context.selected_org:
            org_check = await self._check_org_rules(
                context.selected_org, metadata.client_ip
            )
            if isinstance(org_check, AuthResult):
                return org_check
        
        user = await self._get_user_by_email(db, identifier)
        
        password_hash = user.password_hash if user else None
        password_valid = security_service.verify_password(secret, password_hash)
        
        await self._record_login_attempt(
            db, correlation_id, user, identifier, metadata, password_valid
        )
        
        if not user or not password_valid:
            return FailureResult(
                code="INVALID_CREDENTIALS",
                message=self.INVALID_CREDENTIALS_MSG,
            )
        
        if user.is_locked():
            return FailureResult(
                code="INVALID_CREDENTIALS",
                message=self.INVALID_CREDENTIALS_MSG,
            )
        
        org_id = context.selected_org.id if context.selected_org else None
        mfa_result = await self._check_mfa_requirements(
            db, user, context, metadata.client_ip, org_id
        )
        if isinstance(mfa_result, AuthResult):
            return mfa_result
        
        return await self._create_success_result(db, user, org_id)
    
    async def _continue_mfa_flow(
        self,
        db: AsyncSession,
        session_token: str,
        mfa_code: str,
        correlation_id: str,
    ) -> AuthResult:
        enrollment_session = await mfa_service.get_enrollment_session_by_token(db, session_token)
        
        if enrollment_session:
            if not enrollment_session.is_valid():
                return FailureResult(
                    code="SESSION_EXPIRED",
                    message=self.SESSION_EXPIRED_MSG,
                )
            
            user = await self._get_user_by_id(db, enrollment_session.user_id)
            devices = await mfa_service.get_user_devices(db, enrollment_session.user_id)
            
            if not devices:
                return MFAEnrollmentResult(
                    enrollment_url=f"/mfa/enroll?user={enrollment_session.user_id}",
                    session_token=session_token,
                )
            
            device = mfa_service.get_available_fallback(devices)
            if not device:
                return FailureResult(
                    code="SERVICE_UNAVAILABLE",
                    message=self.SERVICE_UNAVAILABLE_MSG,
                )
            
            challenge, plain_code = await mfa_service.create_challenge(
                db, user, device, enrollment_session.organization_id, enrollment_session.client_ip
            )
            
            if plain_code:
                logger.debug("mfa_code_generated",
                            user_email=user.email,
                            mfa_code=plain_code,
                            message="MFA code generated (DEBUG ONLY - disable in production)")
            
            await mfa_service.complete_enrollment_session(db, enrollment_session)
            
            metrics.record_mfa_challenge(device.device_type.value)
            return MFAChallengeResult(challenge=challenge, device=device)
        
        challenge = await mfa_service.get_challenge_by_token(db, session_token)
        
        if not challenge or not challenge.is_valid():
            return FailureResult(
                code="SESSION_EXPIRED",
                message=self.SESSION_EXPIRED_MSG,
            )
        
        is_valid = await mfa_service.verify_challenge(db, challenge, mfa_code)
        
        if not is_valid:
            if challenge.attempts >= challenge.max_attempts:
                return FailureResult(
                    code="SESSION_EXPIRED",
                    message=self.SESSION_EXPIRED_MSG,
                )
            return FailureResult(
                code="INVALID_CREDENTIALS",
                message=self.INVALID_CREDENTIALS_MSG,
            )
        
        user = await self._get_user_by_id(db, challenge.user_id)
        return await self._create_success_result(db, user, challenge.organization_id)
    
    async def _handle_org_selection(
        self,
        db: AsyncSession,
        context: AuthContext,
        identifier: str,
        secret: str,
    ) -> OrgSelectionResult:
        user = await self._get_user_by_email(db, identifier)
        password_hash = user.password_hash if user else None
        
        if not security_service.verify_password(secret, password_hash):
            return FailureResult(
                code="INVALID_CREDENTIALS",
                message=self.INVALID_CREDENTIALS_MSG,
            )
        
        if not user or user.is_locked():
            return FailureResult(
                code="INVALID_CREDENTIALS",
                message=self.INVALID_CREDENTIALS_MSG,
            )
        
        session_token = security_service.generate_session_token()
        
        return OrgSelectionResult(
            organizations=[
                {"id": org.id, "display_name": org.display_name}
                for org in context.organizations
            ],
            session_token=session_token,
        )
    
    async def _check_org_rules(
        self,
        org: Organization,
        client_ip: Optional[str],
    ) -> Optional[AuthResult]:
        if org.requires_sso():
            return SSORedirectResult(
                redirect_url=org.sso_redirect_url or f"/sso/{org.slug}",
                provider=org.sso_provider.value if org.sso_provider else "saml",
                organization=org,
            )
        
        if org.ip_whitelist_enabled and client_ip:
            if not self._is_ip_allowed(client_ip, org.get_allowed_ip_ranges()):
                return FailureResult(
                    code="IP_RESTRICTED",
                    message=self.IP_RESTRICTED_MSG,
                )
        
        return None
    
    async def _check_mfa_requirements(
        self,
        db: AsyncSession,
        user: User,
        context: AuthContext,
        client_ip: Optional[str],
        org_id: Optional[str],
    ) -> Optional[AuthResult]:
        mfa_required = False
        if context.is_b2b and context.selected_org:
            mfa_required = context.selected_org.mfa_required
        
        if not mfa_required:
            return None
        
        devices = await mfa_service.get_user_devices(db, user.id)
        
        if not devices:
            enrollment_session = await mfa_service.create_enrollment_session(
                db, user.id, org_id, client_ip
            )
            
            return MFAEnrollmentResult(
                enrollment_url=f"/mfa/enroll?user={user.id}",
                session_token=enrollment_session.session_token,
            )
        
        device = mfa_service.get_available_fallback(devices)
        
        if not device:
            return FailureResult(
                code="SERVICE_UNAVAILABLE",
                message=self.SERVICE_UNAVAILABLE_MSG,
            )
        
        challenge, plain_code = await mfa_service.create_challenge(
            db, user, device, org_id, client_ip
        )
        
        if plain_code:
            logger.debug("mfa_code_generated", 
                        user_email=user.email, 
                        mfa_code=plain_code,
                        message="MFA code generated (DEBUG ONLY - disable in production)")
        
        metrics.record_mfa_challenge(device.device_type.value)
        
        return MFAChallengeResult(challenge=challenge, device=device)
    
    async def _create_success_result(
        self,
        db: AsyncSession,
        user: User,
        organization_id: Optional[str],
    ) -> SuccessResult:
        access_token, expires_in = security_service.generate_access_token(
            user.id, user.email, organization_id
        )
        refresh_token = security_service.generate_refresh_token(user.id)
        
        user.last_login_at = datetime.utcnow()
        user.failed_login_attempts = 0
        user.locked_until = None
        await db.commit()
        
        return SuccessResult(
            user=user,
            access_token=access_token,
            refresh_token=refresh_token,
            expires_in=expires_in,
            organization_id=organization_id,
        )
    
    async def _get_user_by_email(
        self,
        db: AsyncSession,
        email: str,
    ) -> Optional[User]:
        query = select(User).where(User.email == email.lower())
        result = await db.execute(query)
        return result.scalar_one_or_none()
    
    async def _get_user_by_id(
        self,
        db: AsyncSession,
        user_id: str,
    ) -> Optional[User]:
        query = select(User).where(User.id == user_id)
        result = await db.execute(query)
        return result.scalar_one_or_none()
    
    async def _is_rate_limited(
        self,
        db: AsyncSession,
        email: str,
        client_ip: Optional[str],
    ) -> bool:
        cutoff = datetime.utcnow() - timedelta(minutes=settings.LOCKOUT_DURATION_MINUTES)
        
        query = select(LoginAttempt).where(
            and_(
                LoginAttempt.email == email.lower(),
                LoginAttempt.attempted_at > cutoff,
                LoginAttempt.success == False,
            )
        )
        
        result = await db.execute(query)
        failed_attempts = len(list(result.scalars().all()))
        
        return failed_attempts >= settings.MAX_LOGIN_ATTEMPTS
    
    async def _get_lockout_remaining(
        self,
        db: AsyncSession,
        email: str,
    ) -> int:
        return settings.LOCKOUT_DURATION_MINUTES * 60
    
    async def _record_login_attempt(
        self,
        db: AsyncSession,
        correlation_id: str,
        user: Optional[User],
        email: str,
        metadata: LoginMetadata,
        success: bool,
    ):
        attempt = LoginAttempt(
            id=str(uuid.uuid4()),
            correlation_id=correlation_id,
            user_id=user.id if user else None,
            email=email.lower(),
            ip_address=metadata.client_ip,
            user_agent=metadata.user_agent,
            success=success,
            failure_reason=None if success else "invalid_credentials",
            attempted_at=datetime.utcnow(),
        )
        db.add(attempt)
        
        if user and not success:
            user.failed_login_attempts += 1
            if user.failed_login_attempts >= settings.MAX_LOGIN_ATTEMPTS:
                user.locked_until = datetime.utcnow() + timedelta(
                    minutes=settings.LOCKOUT_DURATION_MINUTES
                )
        
        await db.commit()
    
    def _is_ip_allowed(self, client_ip: str, allowed_ranges: list) -> bool:
        if not allowed_ranges:
            return True
        
        try:
            ip = ipaddress.ip_address(client_ip)
            for cidr in allowed_ranges:
                network = ipaddress.ip_network(cidr, strict=False)
                if ip in network:
                    return True
            return False
        except ValueError:
            return False


auth_service = AuthService()
