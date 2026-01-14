# Design Decisions & Trade-offs

This document explains the key design decisions made in the GraphQL Context-Aware Login Service and the trade-offs considered for each.

## Core Design Decisions

### 1. Single Login Mutation

**Decision**: Use a single `login` mutation for all authentication scenarios instead of separate mutations for D2C, B2B, SSO, etc.

**Trade-offs**:
| Pros | Cons |
|------|------|
| Simpler API surface | More complex resolver logic |
| Single integration point for clients | Clients must handle multiple response types |
| Context inference is transparent | Harder to optimize for specific flows |

**Rationale**: A unified endpoint provides better developer experience and allows the backend to evolve auth logic without API changes. The complexity is encapsulated server-side where it belongs.

### 2. Polymorphic Response Types

**Decision**: Use GraphQL union types for responses (`LoginSuccess`, `MFAChallenge`, `SSORedirect`, etc.) instead of a single response with nullable fields.

**Trade-offs**:
| Pros | Cons |
|------|------|
| Type-safe, clear contract | Clients need fragment handling |
| Self-documenting API | Slightly more complex queries |
| No ambiguous null fields | Learning curve for new developers |

**Rationale**: Union types make the API contract explicit. Each response type clearly defines what data is available, reducing runtime errors and improving IDE support.

### 3. Domain-Based Context Inference

**Decision**: Infer D2C vs B2B context from email domain rather than explicit client parameters.

**Trade-offs**:
| Pros | Cons |
|------|------|
| Can't be spoofed by client | Personal emails can't be B2B |
| Automatic, transparent | Requires domain claiming by orgs |
| Single flow for all users | Edge cases with multi-org domains |

**Rationale**: Domain-based inference prevents clients from incorrectly claiming B2B status. Personal email domains (gmail, outlook, etc.) naturally fall into D2C, which aligns with typical use cases.

**Mitigation for Personal Email B2B**: The metadata parameter could be extended to allow organization-specific login URLs or API keys for users who need B2B access with personal email addresses.

### 4. Session Tokens for Multi-Step Auth

**Decision**: Use server-generated session tokens to maintain state between authentication steps rather than client-side state.

**Trade-offs**:
| Pros | Cons |
|------|------|
| Prevents replay attacks | Requires server-side session storage |
| Server controls timeout | Slightly higher latency |
| State can't be tampered | Additional database queries |

**Rationale**: Security trumps performance here. Client-side state could be manipulated to bypass MFA or organization selection. Session tokens also enable server-side rate limiting per authentication attempt.

### 5. Generic Error Messages

**Decision**: Return generic, non-specific error messages for authentication failures.

**Trade-offs**:
| Pros | Cons |
|------|------|
| Prevents user enumeration | Harder for users to debug |
| Security best practice | May frustrate legitimate users |
| Consistent response times | Requires good logging/support |

**Rationale**: User enumeration attacks are a significant security risk. Specific error messages like "user not found" vs "wrong password" allow attackers to determine valid email addresses. The correlation ID system enables support debugging without exposing information to attackers.

## Edge Case Handling

### Edge Case 1: Same Domain Maps to Multiple Organizations

**Solution**: Return `OrgSelectionChallenge` with a list of organizations.

**Flow**:
1. Password verified first (to not leak org membership)
2. Return masked organization list (display names only)
3. Client shows picker, user selects org
4. Re-submit with `selected_org_id` in metadata

**Consideration**: We verify credentials before showing org list to prevent organization enumeration attacks.

### Edge Case 2: Organization Supports Both SSO and Password

**Solution**: `AuthMode.HYBRID` setting with password preference.

**Flow**:
1. If `auth_mode == HYBRID`, allow password login
2. Client can optionally initiate SSO via separate endpoint
3. Organizations can configure preference in admin

**Consideration**: Password is preferred for HYBRID because SSO redirect requires browser navigation that may not work in all clients (mobile apps, CLI tools).

### Edge Case 3: D2C User Later Joins B2B Organization

**Solution**: Domain check happens at login time, not registration time.

**Flow**:
1. User registered with @newcompany.com (was D2C)
2. NewCompany onboards and claims the domain
3. Next login, user gets B2B flow automatically
4. User organization record created (or prompted to join)

**Consideration**: No migration script needed. The context inference is dynamic and reflects current domain ownership.

### Edge Case 4: MFA Required but No Enrolled Device

**Solution**: Return `MFAEnrollmentRequired` with enrollment URL.

**Flow**:
1. Password verified
2. Org requires MFA, user has no devices
3. Return enrollment URL with session token
4. User enrolls device via separate flow
5. Resume login with session token

**Consideration**: We complete password verification before MFA check to not reveal MFA requirements to attackers.

### Edge Case 5: MFA Provider Partially Unavailable

**Solution**: Fallback chain with order: TOTP → SMS → Email.

**Flow**:
1. Check primary MFA device availability
2. If unavailable, check next in fallback order
3. If all unavailable, return `SERVICE_UNAVAILABLE`
4. Include suggested retry time

**Consideration**: TOTP is preferred because it works offline. SMS and Email depend on external providers and network connectivity.

## Performance Considerations

### Target: P95 < 300ms (excluding external providers)

**Optimizations Applied**:

1. **Async Database Access**: All DB operations use async SQLAlchemy
2. **Eager Loading**: Related objects loaded in single query (organizations, MFA devices)
3. **Indexed Lookups**: Email, domain, and session token columns indexed
4. **Connection Pooling**: SQLAlchemy manages connection pool
5. **Password Hashing Tuning**: Argon2 parameters balanced for security vs speed

**Excluded from P95**:
- SSO provider redirects (not measured, client-side)
- SMS delivery (async, fire-and-forget)
- Email delivery (async, fire-and-forget)

## Future Improvements

1. **Redis Session Store**: Replace DB-based sessions with Redis for better performance
2. **Distributed Rate Limiting**: Use Redis for cross-node rate limiting
3. **WebAuthn Support**: Add FIDO2 hardware key support
4. **Risk-Based Auth**: Add device fingerprinting and adaptive MFA
5. **Audit Logging**: Stream login events to SIEM system
