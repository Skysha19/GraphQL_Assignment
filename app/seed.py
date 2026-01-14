import uuid
from datetime import datetime
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import User, UserOrganization, UserStatus
from app.models.organization import Organization, OrganizationDomain, AuthMode, SSOProvider
from app.models.mfa import MFADevice, MFAType
from app.services.security import security_service


async def seed_database(db: AsyncSession):
    
    acme = Organization(
        id=str(uuid.uuid4()),
        name="Acme Corporation",
        display_name="Acme Corp",
        slug="acme",
        auth_mode=AuthMode.SSO_ONLY,
        sso_provider=SSOProvider.OKTA,
        sso_redirect_url="https://acme.okta.com/sso/authorize",
        mfa_required=False,
        is_active=True,
    )
    
    techstart = Organization(
        id=str(uuid.uuid4()),
        name="TechStart Inc",
        display_name="TechStart",
        slug="techstart",
        auth_mode=AuthMode.PASSWORD_ONLY,
        mfa_required=True,
        is_active=True,
    )
    
    globalcorp = Organization(
        id=str(uuid.uuid4()),
        name="Global Corporation",
        display_name="GlobalCorp",
        slug="globalcorp",
        auth_mode=AuthMode.HYBRID,
        sso_provider=SSOProvider.GOOGLE,
        sso_redirect_url="https://accounts.google.com/o/oauth2/v2/auth",
        mfa_required=False,
        ip_whitelist_enabled=True,
        allowed_ip_ranges='["10.0.0.0/8", "192.168.0.0/16", "127.0.0.1/32"]',
        is_active=True,
    )
    
    consulting = Organization(
        id=str(uuid.uuid4()),
        name="Consulting Group LLC",
        display_name="Consulting Group",
        slug="consulting",
        auth_mode=AuthMode.PASSWORD_ONLY,
        mfa_required=False,
        is_active=True,
    )
    
    db.add_all([acme, techstart, globalcorp, consulting])
    
    db.add(OrganizationDomain(
        id=str(uuid.uuid4()),
        domain="acme.com",
        organization_id=acme.id,
        is_verified=True,
        is_primary=True,
    ))
    
    db.add(OrganizationDomain(
        id=str(uuid.uuid4()),
        domain="techstart.io",
        organization_id=techstart.id,
        is_verified=True,
        is_primary=True,
    ))
    
    db.add(OrganizationDomain(
        id=str(uuid.uuid4()),
        domain="globalcorp.com",
        organization_id=globalcorp.id,
        is_verified=True,
        is_primary=True,
    ))
    
    db.add(OrganizationDomain(
        id=str(uuid.uuid4()),
        domain="shared-domain.com",
        organization_id=consulting.id,
        is_verified=True,
        is_primary=True,
    ))
    
    db.add(OrganizationDomain(
        id=str(uuid.uuid4()),
        domain="shared-domain.com",
        organization_id=globalcorp.id,
        is_verified=True,
        is_primary=False,
    ))
    
    d2c_user = User(
        id=str(uuid.uuid4()),
        email="john.doe@gmail.com",
        email_domain="gmail.com",
        password_hash=security_service.hash_password("Password123!"),
        status=UserStatus.ACTIVE,
    )
    
    acme_user = User(
        id=str(uuid.uuid4()),
        email="alice@acme.com",
        email_domain="acme.com",
        password_hash=None,
        status=UserStatus.ACTIVE,
    )
    
    techstart_user_id = str(uuid.uuid4())
    techstart_user = User(
        id=techstart_user_id,
        email="bob@techstart.io",
        email_domain="techstart.io",
        password_hash=security_service.hash_password("SecurePass456!"),
        status=UserStatus.ACTIVE,
    )
    
    techstart_user_no_mfa = User(
        id=str(uuid.uuid4()),
        email="charlie@techstart.io",
        email_domain="techstart.io",
        password_hash=security_service.hash_password("NoMFA789!"),
        status=UserStatus.ACTIVE,
    )
    
    globalcorp_user = User(
        id=str(uuid.uuid4()),
        email="diana@globalcorp.com",
        email_domain="globalcorp.com",
        password_hash=security_service.hash_password("GlobalPass!"),
        status=UserStatus.ACTIVE,
    )
    
    contractor_user = User(
        id=str(uuid.uuid4()),
        email="contractor@shared-domain.com",
        email_domain="shared-domain.com",
        password_hash=security_service.hash_password("Contractor123!"),
        status=UserStatus.ACTIVE,
    )
    
    transitioning_user = User(
        id=str(uuid.uuid4()),
        email="newbie@techstart.io",
        email_domain="techstart.io",
        password_hash=security_service.hash_password("Newbie123!"),
        status=UserStatus.ACTIVE,
    )
    
    db.add_all([
        d2c_user, acme_user, techstart_user, techstart_user_no_mfa,
        globalcorp_user, contractor_user, transitioning_user
    ])
    
    db.add(UserOrganization(
        id=str(uuid.uuid4()),
        user_id=acme_user.id,
        organization_id=acme.id,
        role="employee",
        is_primary=True,
    ))
    
    db.add(UserOrganization(
        id=str(uuid.uuid4()),
        user_id=techstart_user.id,
        organization_id=techstart.id,
        role="employee",
        is_primary=True,
    ))
    
    db.add(UserOrganization(
        id=str(uuid.uuid4()),
        user_id=techstart_user_no_mfa.id,
        organization_id=techstart.id,
        role="employee",
        is_primary=True,
    ))
    
    db.add(UserOrganization(
        id=str(uuid.uuid4()),
        user_id=globalcorp_user.id,
        organization_id=globalcorp.id,
        role="employee",
        is_primary=True,
    ))
    
    db.add(UserOrganization(
        id=str(uuid.uuid4()),
        user_id=contractor_user.id,
        organization_id=consulting.id,
        role="contractor",
        is_primary=True,
    ))
    
    db.add(UserOrganization(
        id=str(uuid.uuid4()),
        user_id=contractor_user.id,
        organization_id=globalcorp.id,
        role="contractor",
        is_primary=False,
    ))
    
    db.add(MFADevice(
        id=str(uuid.uuid4()),
        user_id=techstart_user_id,
        device_type=MFAType.TOTP,
        device_name="Authenticator App",
        secret_key="JBSWY3DPEHPK3PXP",
        is_verified=True,
        is_primary=True,
        is_active=True,
    ))
    
    db.add(MFADevice(
        id=str(uuid.uuid4()),
        user_id=techstart_user_id,
        device_type=MFAType.SMS,
        device_name="Work Phone",
        phone_number="+1234567890",
        is_verified=True,
        is_primary=False,
        is_active=True,
    ))
    
    await db.commit()
    
    from app.logger import get_logger
    logger = get_logger(__name__)
    
    logger.info("database_seeded", message="Database seeded successfully with test data")
    logger.info("test_users_available", 
                d2c_user="john.doe@gmail.com",
                b2b_sso="alice@acme.com",
                b2b_mfa="bob@techstart.io",
                b2b_no_mfa="charlie@techstart.io",
                b2b_hybrid="diana@globalcorp.com",
                multi_org="contractor@shared-domain.com",
                message="Test users created. All passwords match pattern: <Name>Pass123!")
