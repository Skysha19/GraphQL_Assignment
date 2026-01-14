# Security Documentation

This document details the security measures implemented in the GraphQL Context-Aware Login Service.

## Security Principles

1. **Defense in Depth**: Multiple layers of security controls
2. **Fail Secure**: Default to denying access on errors
3. **Least Privilege**: Minimal information exposure
4. **Security by Design**: Security considerations in all design decisions

## Threat Model

### Primary Threats Addressed

| Threat | Risk Level | Mitigation |
|--------|------------|------------|
| Credential Stuffing | High | Rate limiting, account lockout |
| User Enumeration | High | Generic error messages, timing normalization |
| Brute Force | High | Exponential backoff, account lockout |
| Timing Attacks | Medium | Constant-time operations, timing noise |
| Session Hijacking | Medium | Secure session tokens, IP binding |
| SQL Injection | High | Parameterized queries (SQLAlchemy ORM) |
| XSS | Medium | GraphQL type system, no HTML rendering |

## Implementation Details

### 1. Password Security

**Algorithm**: Argon2id (winner of Password Hashing Competition)

**Parameters** (configurable via environment):
```
TIME_COST = 2        # Iterations
MEMORY_COST = 65536  # 64 MB
PARALLELISM = 1      # Threads
```

**Why Argon2id**:
- Resistant to GPU attacks (memory-hard)
- Resistant to side-channel attacks (data-independent)
- OWASP recommended

**Code Location**: `app/services/security.py`

### 2. Timing Attack Prevention

**Problem**: Different response times for valid vs invalid users can leak information.

**Solution**:

```python
def verify_password(self, password: str, password_hash: Optional[str]) -> bool:
    # Always hash against something to normalize timing
    hash_to_verify = password_hash if password_hash else self._dummy_hash
    
    try:
        self.password_hasher.verify(hash_to_verify, password)
        return password_hash is not None
    except VerifyMismatchError:
        return False
```

**Additional Measures**:
- `hmac.compare_digest()` for string comparisons
- Optional timing noise (`add_timing_noise()`)

### 3. User Enumeration Prevention

**Problem**: Different error messages reveal user existence.

**Solution**: All credential failures return the same error:
```python
INVALID_CREDENTIALS_MSG = "The credentials provided are invalid."
```

**Scenarios returning this message**:
- User not found
- Wrong password
- Account locked
- Account inactive

**Correlation ID**: Each response includes a correlation ID for support debugging without exposing details to the user.

### 4. Rate Limiting

**Implementation**: Per-email rate limiting with configurable thresholds.

**Default Configuration**:
```
MAX_LOGIN_ATTEMPTS = 5       # Attempts before lockout
LOCKOUT_DURATION = 15 min    # Lockout period
```

**Strategy**:
1. Track failed attempts by email (not IP only - to handle NAT)
2. Exponential backoff not implemented (considered for future)
3. Account lockout after threshold
4. Clear on successful login

**Code Location**: `app/services/auth_service.py`

### 5. Session Token Security

**Purpose**: Maintain state for multi-step authentication (MFA, org selection).

**Properties**:
- 256-bit random tokens (`secrets.token_hex(32)`)
- Server-side storage (cannot be tampered)
- Expiration (5 minutes for MFA)
- Single-use (marked used after verification)
- Maximum attempts (3 per challenge)

**Storage**: Database table `mfa_challenges`

### 6. JWT Token Security

**Access Token**:
- Algorithm: HS256 (configurable)
- Expiry: 60 minutes (configurable)
- Claims: `sub`, `email`, `org_id`, `iat`, `exp`, `type`

**Refresh Token**:
- Longer expiry (30 days)
- Unique `jti` claim for revocation tracking
- Stored separately from access tokens

**Best Practices**:
- Secret key from environment variable
- Token type included to prevent token confusion
- Standard claims used

### 7. IP Restrictions (B2B)

**Implementation**: CIDR range matching for organization access control.

**Configuration** (per organization):
```json
{
  "ip_whitelist_enabled": true,
  "allowed_ip_ranges": ["10.0.0.0/8", "192.168.0.0/16"]
}
```

**Validation**:
```python
def _is_ip_allowed(self, client_ip: str, allowed_ranges: list) -> bool:
    ip = ipaddress.ip_address(client_ip)
    for cidr in allowed_ranges:
        network = ipaddress.ip_network(cidr, strict=False)
        if ip in network:
            return True
    return False
```

### 8. Correlation IDs

**Purpose**: Debug and audit without exposing internal state.

**Implementation**:
- Generated per request (`uuid.uuid4()`)
- Propagated via middleware
- Included in all responses
- Logged with all operations
- Stored in `login_attempts` table

**Header**: `X-Correlation-ID` (client can provide or server generates)

### 9. SQL Injection Prevention

**Strategy**: SQLAlchemy ORM with parameterized queries.

**Example**:
```python
# Safe: Parameters are escaped by SQLAlchemy
query = select(User).where(User.email == email.lower())
```

**No raw SQL**: All database operations use the ORM.

### 10. Audit Logging

**What's Logged**:
- All login attempts (success/failure)
- Correlation IDs
- IP addresses
- User agents
- Timestamps
- Failure reasons (internal use only)

**Storage**: `login_attempts` table

**Retention**: Not configured (should be based on compliance requirements)

## Security Headers

**Recommended** (to be configured in production):
```
Content-Security-Policy: default-src 'self'
X-Content-Type-Options: nosniff
X-Frame-Options: DENY
Strict-Transport-Security: max-age=31536000; includeSubDomains
```

## Production Recommendations

### Must-Do Before Production

1. **Change SECRET_KEY**: Use cryptographically secure random value
2. **Enable HTTPS**: Use TLS 1.3 where possible
3. **Review CORS**: Restrict allowed origins
4. **Add WAF**: Web Application Firewall for additional protection
5. **Enable Audit Log shipping**: To SIEM or logging service
6. **Set up alerting**: For unusual login patterns

### Recommended Improvements

1. **Redis-based rate limiting**: For distributed deployments
2. **Device fingerprinting**: Detect suspicious device changes
3. **Geo-IP blocking**: If users are region-specific
4. **Risk-based MFA**: Challenge only on suspicious activity
5. **Account recovery flow**: Secure password reset process

## Compliance Considerations

### GDPR
- Password hashing is irreversible ✓
- Login logs should have retention policy
- User deletion should remove login history

### SOC 2
- Audit logging implemented ✓
- Access controls via MFA ✓
- Encryption at rest (database level)

### OWASP Top 10 (2021)

| Category | Status |
|----------|--------|
| A01 Broken Access Control | ✓ Auth required for all protected resources |
| A02 Cryptographic Failures | ✓ Argon2id, JWT with secure key |
| A03 Injection | ✓ SQLAlchemy ORM, parameterized queries |
| A04 Insecure Design | ✓ Threat modeling applied |
| A05 Security Misconfiguration | ⚠️ Production config needed |
| A06 Vulnerable Components | ⚠️ Regular dependency updates needed |
| A07 Authentication Failures | ✓ Rate limiting, MFA, secure passwords |
| A08 Integrity Failures | ✓ JWT signatures |
| A09 Logging Failures | ✓ Correlation IDs, audit logs |
| A10 SSRF | N/A No external URL fetching |
