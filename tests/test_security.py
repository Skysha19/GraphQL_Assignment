import pytest
from app.services.security import security_service


class TestPasswordHashing:
    
    def test_hash_password_creates_hash(self):
        password = "SecureP@ss123"
        hash_result = security_service.hash_password(password)
        
        assert hash_result is not None
        assert hash_result != password
        assert len(hash_result) > 50
    
    def test_hash_is_different_each_time(self):
        password = "SamePassword123"
        hash1 = security_service.hash_password(password)
        hash2 = security_service.hash_password(password)
        
        assert hash1 != hash2
    
    def test_verify_correct_password(self):
        password = "TestPassword123!"
        hash_result = security_service.hash_password(password)
        
        is_valid = security_service.verify_password(password, hash_result)
        assert is_valid is True
    
    def test_verify_wrong_password(self):
        password = "CorrectPassword"
        wrong_password = "WrongPassword"
        hash_result = security_service.hash_password(password)
        
        is_valid = security_service.verify_password(wrong_password, hash_result)
        assert is_valid is False
    
    def test_verify_against_none_hash(self):
        is_valid = security_service.verify_password("anypassword", None)
        assert is_valid is False


class TestConstantTimeComparison:
    
    def test_equal_strings(self):
        result = security_service.constant_time_compare("hello", "hello")
        assert result is True
    
    def test_different_strings(self):
        result = security_service.constant_time_compare("hello", "world")
        assert result is False
    
    def test_different_lengths(self):
        result = security_service.constant_time_compare("short", "longer_string")
        assert result is False


class TestTokenGeneration:
    
    def test_correlation_id_format(self):
        cid = security_service.generate_correlation_id()
        
        assert len(cid) == 32
        assert all(c in "0123456789abcdef" for c in cid)
    
    def test_session_token_format(self):
        token = security_service.generate_session_token()
        
        assert len(token) == 64
        assert all(c in "0123456789abcdef" for c in token)
    
    def test_mfa_code_format(self):
        code = security_service.generate_mfa_code(6)
        
        assert len(code) == 6
        assert code.isdigit()
    
    def test_mfa_code_custom_length(self):
        code = security_service.generate_mfa_code(8)
        assert len(code) == 8


class TestJWTGeneration:
    
    def test_access_token_generation(self):
        import jwt
        from app.config import get_settings
        
        settings = get_settings()
        token, expires_in = security_service.generate_access_token(
            user_id="user-123",
            email="test@example.com",
            organization_id="org-456",
        )
        
        assert token is not None
        assert expires_in == settings.JWT_EXPIRY_MINUTES * 60
        
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.JWT_ALGORITHM])
        assert payload["sub"] == "user-123"
        assert payload["email"] == "test@example.com"
        assert payload["org_id"] == "org-456"
        assert payload["type"] == "access"
    
    def test_refresh_token_generation(self):
        import jwt
        from app.config import get_settings
        
        settings = get_settings()
        token = security_service.generate_refresh_token("user-123")
        
        assert token is not None
        
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.JWT_ALGORITHM])
        assert payload["sub"] == "user-123"
        assert payload["type"] == "refresh"
        assert "jti" in payload


class TestMFACodeVerification:
    
    def test_hash_mfa_code(self):
        code = "123456"
        hash_result = security_service.hash_mfa_code(code)
        
        assert hash_result != code
        assert len(hash_result) == 64
    
    def test_verify_mfa_code_correct(self):
        code = "654321"
        code_hash = security_service.hash_mfa_code(code)
        
        is_valid = security_service.verify_mfa_code(code, code_hash)
        assert is_valid is True
    
    def test_verify_mfa_code_wrong(self):
        code = "123456"
        wrong_code = "000000"
        code_hash = security_service.hash_mfa_code(code)
        
        is_valid = security_service.verify_mfa_code(wrong_code, code_hash)
        assert is_valid is False
