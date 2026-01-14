import enum
from datetime import datetime
from typing import Optional, List
from sqlalchemy import String, Boolean, DateTime, ForeignKey, Enum, Text, Index
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class AuthMode(enum.Enum):
    PASSWORD_ONLY = "password_only"
    SSO_ONLY = "sso_only"
    HYBRID = "hybrid"


class SSOProvider(enum.Enum):
    SAML = "saml"
    OIDC = "oidc"
    GOOGLE = "google"
    MICROSOFT = "microsoft"
    OKTA = "okta"


class Organization(Base):
    __tablename__ = "organizations"
    
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    display_name: Mapped[str] = mapped_column(String(255), nullable=False)
    slug: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    
    auth_mode: Mapped[AuthMode] = mapped_column(Enum(AuthMode), default=AuthMode.PASSWORD_ONLY)
    mfa_required: Mapped[bool] = mapped_column(Boolean, default=False)
    
    sso_provider: Mapped[Optional[SSOProvider]] = mapped_column(Enum(SSOProvider), nullable=True)
    sso_config: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    sso_redirect_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    
    ip_whitelist_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    allowed_ip_ranges: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    
    password_policy: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    session_timeout_minutes: Mapped[int] = mapped_column(default=480)
    
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    domains: Mapped[List["OrganizationDomain"]] = relationship(
        "OrganizationDomain", back_populates="organization", lazy="selectin"
    )
    members: Mapped[List["UserOrganization"]] = relationship(
        "UserOrganization", back_populates="organization", lazy="selectin"
    )
    
    def requires_sso(self) -> bool:
        return self.auth_mode == AuthMode.SSO_ONLY
    
    def allows_password(self) -> bool:
        return self.auth_mode in (AuthMode.PASSWORD_ONLY, AuthMode.HYBRID)
    
    def get_allowed_ip_ranges(self) -> List[str]:
        import json
        if not self.allowed_ip_ranges:
            return []
        try:
            return json.loads(self.allowed_ip_ranges)
        except json.JSONDecodeError:
            return []


from app.models.user import UserOrganization


class OrganizationDomain(Base):
    __tablename__ = "organization_domains"
    
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    domain: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    organization_id: Mapped[str] = mapped_column(String(36), ForeignKey("organizations.id"), nullable=False)
    
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    verified_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    
    is_primary: Mapped[bool] = mapped_column(Boolean, default=False)
    
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    
    organization: Mapped["Organization"] = relationship("Organization", back_populates="domains")
    
    __table_args__ = (
        Index("ix_org_domain", "domain", "organization_id", unique=True),
    )
