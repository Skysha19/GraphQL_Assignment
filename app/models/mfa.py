import enum
from datetime import datetime
from typing import Optional
from sqlalchemy import String, Boolean, DateTime, ForeignKey, Enum, Index
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class MFAType(enum.Enum):
    TOTP = "totp"
    SMS = "sms"
    EMAIL = "email"
    WEBAUTHN = "webauthn"


class MFADevice(Base):
    __tablename__ = "mfa_devices"
    
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), nullable=False)
    
    device_type: Mapped[MFAType] = mapped_column(Enum(MFAType), nullable=False)
    device_name: Mapped[str] = mapped_column(String(100), nullable=False)
    
    secret_key: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    phone_number: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    is_primary: Mapped[bool] = mapped_column(Boolean, default=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    
    last_used_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    verified_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    
    user: Mapped["User"] = relationship("User", back_populates="mfa_devices")
    
    __table_args__ = (
        Index("ix_mfa_user_type", "user_id", "device_type"),
    )
    
    def get_masked_destination(self) -> str:
        if self.device_type == MFAType.SMS:
            if self.phone_number:
                return f"***-***-{self.phone_number[-4:]}"
            return "***"
        elif self.device_type == MFAType.EMAIL:
            return "***@***.***"
        elif self.device_type == MFAType.TOTP:
            return self.device_name
        return "***"


from app.models.user import User


class MFAChallenge(Base):
    __tablename__ = "mfa_challenges"
    
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), nullable=False)
    device_id: Mapped[str] = mapped_column(String(36), ForeignKey("mfa_devices.id"), nullable=False)
    
    session_token: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    challenge_type: Mapped[MFAType] = mapped_column(Enum(MFAType), nullable=False)
    
    code_hash: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    
    is_used: Mapped[bool] = mapped_column(Boolean, default=False)
    attempts: Mapped[int] = mapped_column(default=0)
    max_attempts: Mapped[int] = mapped_column(default=3)
    
    organization_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    client_ip: Mapped[Optional[str]] = mapped_column(String(45), nullable=True)
    
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    verified_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    
    def is_expired(self) -> bool:
        return datetime.utcnow() > self.expires_at
    
    def is_valid(self) -> bool:
        return not self.is_used and not self.is_expired() and self.attempts < self.max_attempts


class MFAEnrollmentSession(Base):
    __tablename__ = "mfa_enrollment_sessions"
    
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), nullable=False)
    
    session_token: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    
    organization_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    client_ip: Mapped[Optional[str]] = mapped_column(String(45), nullable=True)
    
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    
    def is_expired(self) -> bool:
        return datetime.utcnow() > self.expires_at
    
    def is_valid(self) -> bool:
        return self.completed_at is None and not self.is_expired()
