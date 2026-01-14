import enum
from datetime import datetime
from typing import Optional, List
from sqlalchemy import String, Boolean, DateTime, ForeignKey, Enum, Index
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class UserStatus(enum.Enum):
    ACTIVE = "active"
    INACTIVE = "inactive"
    LOCKED = "locked"
    PENDING_VERIFICATION = "pending_verification"


class User(Base):
    __tablename__ = "users"
    
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    email_domain: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    password_hash: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    status: Mapped[UserStatus] = mapped_column(Enum(UserStatus), default=UserStatus.ACTIVE)
    
    failed_login_attempts: Mapped[int] = mapped_column(default=0)
    locked_until: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    last_login_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    password_changed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    organizations: Mapped[List["UserOrganization"]] = relationship(
        "UserOrganization", back_populates="user", lazy="selectin"
    )
    mfa_devices: Mapped[List["MFADevice"]] = relationship(
        "MFADevice", back_populates="user", lazy="selectin"
    )
    login_attempts: Mapped[List["LoginAttempt"]] = relationship(
        "LoginAttempt", back_populates="user", lazy="dynamic"
    )
    
    def is_locked(self) -> bool:
        if self.status == UserStatus.LOCKED:
            return True
        if self.locked_until and self.locked_until > datetime.utcnow():
            return True
        return False
    
    def is_b2b(self) -> bool:
        return len(self.organizations) > 0


from app.models.mfa import MFADevice


class UserOrganization(Base):
    __tablename__ = "user_organizations"
    
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), nullable=False)
    organization_id: Mapped[str] = mapped_column(String(36), ForeignKey("organizations.id"), nullable=False)
    
    role: Mapped[str] = mapped_column(String(50), default="member")
    is_primary: Mapped[bool] = mapped_column(Boolean, default=False)
    
    joined_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    
    user: Mapped["User"] = relationship("User", back_populates="organizations")
    organization: Mapped["Organization"] = relationship("Organization", back_populates="members")
    
    __table_args__ = (
        Index("ix_user_org_unique", "user_id", "organization_id", unique=True),
    )


from app.models.organization import Organization


class LoginAttempt(Base):
    __tablename__ = "login_attempts"
    
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    correlation_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    
    user_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("users.id"), nullable=True)
    email: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    ip_address: Mapped[Optional[str]] = mapped_column(String(45), nullable=True)
    user_agent: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    
    success: Mapped[bool] = mapped_column(Boolean, default=False)
    failure_reason: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    
    auth_type: Mapped[str] = mapped_column(String(20), default="password")
    organization_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    
    attempted_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)
    
    user: Mapped[Optional["User"]] = relationship("User", back_populates="login_attempts")
    
    __table_args__ = (
        Index("ix_login_attempts_ip_email", "ip_address", "email"),
    )
