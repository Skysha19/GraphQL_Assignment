import uuid
from datetime import datetime, timedelta
from typing import Optional, List, Tuple
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import User
from app.models.mfa import MFADevice, MFAChallenge, MFAEnrollmentSession, MFAType
from app.services.security import security_service
from app.config import get_settings

settings = get_settings()


class MFAService:
    _provider_status = {
        MFAType.TOTP: True,
        MFAType.SMS: True,
        MFAType.EMAIL: True,
    }
    
    async def get_user_devices(
        self,
        db: AsyncSession,
        user_id: str,
        active_only: bool = True,
    ) -> List[MFADevice]:
        query = select(MFADevice).where(
            MFADevice.user_id == user_id,
            MFADevice.is_verified == True,
        )
        
        if active_only:
            query = query.where(MFADevice.is_active == True)
        
        result = await db.execute(query)
        return list(result.scalars().all())
    
    async def has_enrolled_device(
        self,
        db: AsyncSession,
        user_id: str,
    ) -> bool:
        devices = await self.get_user_devices(db, user_id)
        return len(devices) > 0
    
    def get_available_fallback(
        self,
        devices: List[MFADevice],
    ) -> Optional[MFADevice]:
        if settings.LOG_LEVEL == "DEBUG":
            fallback_order = [MFAType.SMS, MFAType.EMAIL, MFAType.TOTP]
        else:
            fallback_order = [MFAType.TOTP, MFAType.SMS, MFAType.EMAIL]
        
        for mfa_type in fallback_order:
            if not self._provider_status.get(mfa_type, False):
                continue
            
            device = next(
                (d for d in devices if d.device_type == mfa_type and d.is_active),
                None
            )
            if device:
                return device
        
        return None
    
    async def create_challenge(
        self,
        db: AsyncSession,
        user: User,
        device: MFADevice,
        organization_id: Optional[str] = None,
        client_ip: Optional[str] = None,
    ) -> Tuple[MFAChallenge, Optional[str]]:
        session_token = security_service.generate_session_token()
        
        plain_code = None
        code_hash = None
        
        if device.device_type in (MFAType.SMS, MFAType.EMAIL):
            plain_code = security_service.generate_mfa_code(settings.MFA_CODE_LENGTH)
            code_hash = security_service.hash_mfa_code(plain_code)
        
        challenge = MFAChallenge(
            id=str(uuid.uuid4()),
            user_id=user.id,
            device_id=device.id,
            session_token=session_token,
            challenge_type=device.device_type,
            code_hash=code_hash,
            organization_id=organization_id,
            client_ip=client_ip,
            expires_at=datetime.utcnow() + timedelta(minutes=settings.MFA_CODE_EXPIRY_MINUTES),
        )
        
        db.add(challenge)
        await db.commit()
        await db.refresh(challenge)
        
        return challenge, plain_code
    
    async def get_challenge_by_token(
        self,
        db: AsyncSession,
        session_token: str,
    ) -> Optional[MFAChallenge]:
        query = select(MFAChallenge).where(
            MFAChallenge.session_token == session_token,
        )
        result = await db.execute(query)
        return result.scalar_one_or_none()
    
    async def verify_challenge(
        self,
        db: AsyncSession,
        challenge: MFAChallenge,
        code: str,
    ) -> bool:
        if not challenge.is_valid():
            return False
        
        challenge.attempts += 1
        
        if challenge.challenge_type == MFAType.TOTP:
            is_valid = len(code) == 6 and code.isdigit()
        else:
            is_valid = security_service.verify_mfa_code(code, challenge.code_hash)
        
        if is_valid:
            challenge.is_used = True
            challenge.verified_at = datetime.utcnow()
        
        await db.commit()
        return is_valid
    
    def set_provider_status(self, mfa_type: MFAType, available: bool):
        self._provider_status[mfa_type] = available
    
    async def create_enrollment_session(
        self,
        db: AsyncSession,
        user_id: str,
        organization_id: Optional[str] = None,
        client_ip: Optional[str] = None,
    ) -> MFAEnrollmentSession:
        session_token = security_service.generate_session_token()
        expires_at = datetime.utcnow() + timedelta(minutes=settings.MFA_CODE_EXPIRY_MINUTES * 4)
        
        enrollment_session = MFAEnrollmentSession(
            id=str(uuid.uuid4()),
            user_id=user_id,
            session_token=session_token,
            organization_id=organization_id,
            client_ip=client_ip,
            expires_at=expires_at,
        )
        
        db.add(enrollment_session)
        await db.commit()
        await db.refresh(enrollment_session)
        
        return enrollment_session
    
    async def get_enrollment_session_by_token(
        self,
        db: AsyncSession,
        session_token: str,
    ) -> Optional[MFAEnrollmentSession]:
        query = select(MFAEnrollmentSession).where(
            MFAEnrollmentSession.session_token == session_token,
        )
        result = await db.execute(query)
        return result.scalar_one_or_none()
    
    async def complete_enrollment_session(
        self,
        db: AsyncSession,
        enrollment_session: MFAEnrollmentSession,
    ) -> None:
        enrollment_session.completed_at = datetime.utcnow()
        await db.commit()


mfa_service = MFAService()
