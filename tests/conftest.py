import pytest
import uuid
from datetime import datetime
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker

from app.database import Base
from app.models.user import User, UserOrganization, UserStatus
from app.models.organization import Organization, OrganizationDomain, AuthMode
from app.models.mfa import MFADevice, MFAType
from app.services.security import security_service


TEST_DATABASE_URL = "sqlite+aiosqlite:///:memory:"


@pytest.fixture
async def db_session():
    engine = create_async_engine(TEST_DATABASE_URL, echo=False)
    
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    
    async_session = async_sessionmaker(
        engine,
        class_=AsyncSession,
        expire_on_commit=False,
    )
    
    async with async_session() as session:
        yield session
    
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    
    await engine.dispose()


@pytest.fixture
def d2c_user_data():
    return {
        "id": str(uuid.uuid4()),
        "email": "john@gmail.com",
        "email_domain": "gmail.com",
        "password": "Password123!",
    }


@pytest.fixture
def b2b_org_data():
    return {
        "id": str(uuid.uuid4()),
        "name": "Test Corp",
        "display_name": "Test Corp",
        "slug": "testcorp",
        "domain": "testcorp.com",
    }


@pytest.fixture
async def d2c_user(db_session, d2c_user_data):
    user = User(
        id=d2c_user_data["id"],
        email=d2c_user_data["email"],
        email_domain=d2c_user_data["email_domain"],
        password_hash=security_service.hash_password(d2c_user_data["password"]),
        status=UserStatus.ACTIVE,
    )
    db_session.add(user)
    await db_session.commit()
    return user


@pytest.fixture
async def b2b_org(db_session, b2b_org_data):
    org = Organization(
        id=b2b_org_data["id"],
        name=b2b_org_data["name"],
        display_name=b2b_org_data["display_name"],
        slug=b2b_org_data["slug"],
        auth_mode=AuthMode.PASSWORD_ONLY,
        is_active=True,
    )
    db_session.add(org)
    
    domain = OrganizationDomain(
        id=str(uuid.uuid4()),
        domain=b2b_org_data["domain"],
        organization_id=org.id,
        is_verified=True,
        is_primary=True,
    )
    db_session.add(domain)
    
    await db_session.commit()
    return org


@pytest.fixture
async def b2b_user(db_session, b2b_org):
    user = User(
        id=str(uuid.uuid4()),
        email="alice@testcorp.com",
        email_domain="testcorp.com",
        password_hash=security_service.hash_password("SecurePass456!"),
        status=UserStatus.ACTIVE,
    )
    db_session.add(user)
    
    user_org = UserOrganization(
        id=str(uuid.uuid4()),
        user_id=user.id,
        organization_id=b2b_org.id,
        role="employee",
        is_primary=True,
    )
    db_session.add(user_org)
    
    await db_session.commit()
    return user


@pytest.fixture
async def mfa_org(db_session):
    org = Organization(
        id=str(uuid.uuid4()),
        name="MFA Corp",
        display_name="MFA Corp",
        slug="mfacorp",
        auth_mode=AuthMode.PASSWORD_ONLY,
        mfa_required=True,
        is_active=True,
    )
    db_session.add(org)
    
    domain = OrganizationDomain(
        id=str(uuid.uuid4()),
        domain="mfacorp.com",
        organization_id=org.id,
        is_verified=True,
        is_primary=True,
    )
    db_session.add(domain)
    
    await db_session.commit()
    return org


@pytest.fixture
async def mfa_user_with_device(db_session, mfa_org):
    user = User(
        id=str(uuid.uuid4()),
        email="bob@mfacorp.com",
        email_domain="mfacorp.com",
        password_hash=security_service.hash_password("MFAPass789!"),
        status=UserStatus.ACTIVE,
    )
    db_session.add(user)
    
    user_org = UserOrganization(
        id=str(uuid.uuid4()),
        user_id=user.id,
        organization_id=mfa_org.id,
        role="employee",
        is_primary=True,
    )
    db_session.add(user_org)
    
    device = MFADevice(
        id=str(uuid.uuid4()),
        user_id=user.id,
        device_type=MFAType.TOTP,
        device_name="Test Auth App",
        is_verified=True,
        is_primary=True,
        is_active=True,
    )
    db_session.add(device)
    
    await db_session.commit()
    return user


@pytest.fixture
async def mfa_user_no_device(db_session, mfa_org):
    user = User(
        id=str(uuid.uuid4()),
        email="charlie@mfacorp.com",
        email_domain="mfacorp.com",
        password_hash=security_service.hash_password("NoDevice123!"),
        status=UserStatus.ACTIVE,
    )
    db_session.add(user)
    
    user_org = UserOrganization(
        id=str(uuid.uuid4()),
        user_id=user.id,
        organization_id=mfa_org.id,
        role="employee",
        is_primary=True,
    )
    db_session.add(user_org)
    
    await db_session.commit()
    return user
