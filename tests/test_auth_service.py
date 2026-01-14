import pytest
from app.services.auth_service import (
    auth_service,
    LoginMetadata,
    SuccessResult,
    MFAChallengeResult,
    MFAEnrollmentResult,
    FailureResult,
)


class TestD2CAuthentication:
    
    @pytest.mark.asyncio
    async def test_successful_d2c_login(self, db_session, d2c_user, d2c_user_data):
        result = await auth_service.authenticate(
            db=db_session,
            identifier=d2c_user_data["email"],
            secret=d2c_user_data["password"],
        )
        
        assert isinstance(result, SuccessResult)
        assert result.user.email == d2c_user_data["email"]
        assert result.access_token is not None
        assert result.refresh_token is not None
        assert result.organization_id is None
    
    @pytest.mark.asyncio
    async def test_d2c_wrong_password(self, db_session, d2c_user, d2c_user_data):
        result = await auth_service.authenticate(
            db=db_session,
            identifier=d2c_user_data["email"],
            secret="wrong_password",
        )
        
        assert isinstance(result, FailureResult)
        assert result.code == "INVALID_CREDENTIALS"
    
    @pytest.mark.asyncio
    async def test_nonexistent_user(self, db_session):
        result = await auth_service.authenticate(
            db=db_session,
            identifier="nobody@nowhere.com",
            secret="anypassword",
        )
        
        assert isinstance(result, FailureResult)
        assert result.code == "INVALID_CREDENTIALS"
        assert "invalid" in result.message.lower()


class TestB2BAuthentication:
    
    @pytest.mark.asyncio
    async def test_successful_b2b_login(self, db_session, b2b_user, b2b_org):
        result = await auth_service.authenticate(
            db=db_session,
            identifier="alice@testcorp.com",
            secret="SecurePass456!",
        )
        
        assert isinstance(result, SuccessResult)
        assert result.organization_id == b2b_org.id
    
    @pytest.mark.asyncio
    async def test_b2b_with_mfa_challenge(
        self, db_session, mfa_user_with_device, mfa_org
    ):
        result = await auth_service.authenticate(
            db=db_session,
            identifier="bob@mfacorp.com",
            secret="MFAPass789!",
        )
        
        assert isinstance(result, MFAChallengeResult)
        assert result.challenge.session_token is not None
    
    @pytest.mark.asyncio
    async def test_b2b_mfa_no_device(self, db_session, mfa_user_no_device, mfa_org):
        result = await auth_service.authenticate(
            db=db_session,
            identifier="charlie@mfacorp.com",
            secret="NoDevice123!",
        )
        
        assert isinstance(result, MFAEnrollmentResult)
        assert result.enrollment_url is not None


class TestSecurityMeasures:
    
    @pytest.mark.asyncio
    async def test_locked_account_generic_error(self, db_session, d2c_user):
        from datetime import datetime, timedelta
        from app.models.user import UserStatus
        
        d2c_user.status = UserStatus.LOCKED
        d2c_user.locked_until = datetime.utcnow() + timedelta(hours=1)
        await db_session.commit()
        
        result = await auth_service.authenticate(
            db=db_session,
            identifier=d2c_user.email,
            secret="Password123!",
        )
        
        assert isinstance(result, FailureResult)
        assert result.code == "INVALID_CREDENTIALS"
    
    @pytest.mark.asyncio
    async def test_correlation_id_passed_through(self, db_session, d2c_user, d2c_user_data):
        result = await auth_service.authenticate(
            db=db_session,
            identifier=d2c_user_data["email"],
            secret=d2c_user_data["password"],
            correlation_id="test-correlation-123",
        )
        
        assert isinstance(result, SuccessResult)


class TestIPRestrictions:
    
    @pytest.mark.asyncio
    async def test_ip_outside_whitelist(self, db_session, b2b_org, b2b_user):
        b2b_org.ip_whitelist_enabled = True
        b2b_org.allowed_ip_ranges = '["10.0.0.0/8"]'
        await db_session.commit()
        
        metadata = LoginMetadata(client_ip="192.168.1.1")
        
        result = await auth_service.authenticate(
            db=db_session,
            identifier="alice@testcorp.com",
            secret="SecurePass456!",
            metadata=metadata,
        )
        
        assert isinstance(result, FailureResult)
        assert result.code == "IP_RESTRICTED"
    
    @pytest.mark.asyncio
    async def test_ip_inside_whitelist(self, db_session, b2b_org, b2b_user):
        b2b_org.ip_whitelist_enabled = True
        b2b_org.allowed_ip_ranges = '["192.168.0.0/16"]'
        await db_session.commit()
        
        metadata = LoginMetadata(client_ip="192.168.1.1")
        
        result = await auth_service.authenticate(
            db=db_session,
            identifier="alice@testcorp.com",
            secret="SecurePass456!",
            metadata=metadata,
        )
        
        assert isinstance(result, SuccessResult)
