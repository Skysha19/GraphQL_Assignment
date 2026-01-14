# Login Flow State Machine

This document describes the login flow as a state machine, showing all possible states and transitions.

## State Machine Diagram

```mermaid
stateDiagram-v2
    [*] --> INITIAL: Login Request Received
    
    INITIAL --> RATE_LIMITED: Rate limit exceeded
    INITIAL --> CONTEXT_INFERENCE: Rate limit OK
    
    CONTEXT_INFERENCE --> D2C_FLOW: No org match
    CONTEXT_INFERENCE --> B2B_SINGLE: 1 org match
    CONTEXT_INFERENCE --> B2B_MULTI: Multiple org matches
    
    B2B_MULTI --> ORG_SELECTION: Password valid
    B2B_MULTI --> FAILED: Password invalid
    ORG_SELECTION --> B2B_SINGLE: Org selected
    
    B2B_SINGLE --> SSO_REDIRECT: Auth mode = SSO_ONLY
    B2B_SINGLE --> IP_CHECK: Auth mode = PASSWORD/HYBRID
    
    IP_CHECK --> IP_DENIED: IP not in whitelist
    IP_CHECK --> PASSWORD_VERIFY: IP allowed
    
    D2C_FLOW --> PASSWORD_VERIFY: Continue
    
    PASSWORD_VERIFY --> FAILED: Invalid credentials
    PASSWORD_VERIFY --> MFA_CHECK: Password valid
    
    MFA_CHECK --> SUCCESS: MFA not required
    MFA_CHECK --> MFA_ENROLLMENT: MFA required, no device
    MFA_CHECK --> MFA_CHALLENGE: MFA required, device enrolled
    MFA_CHECK --> SERVICE_UNAVAILABLE: All MFA providers down
    
    MFA_CHALLENGE --> MFA_VERIFY: Code submitted
    MFA_VERIFY --> SUCCESS: Code valid
    MFA_VERIFY --> FAILED: Code invalid, max attempts
    MFA_VERIFY --> MFA_CHALLENGE: Code invalid, retry
    
    RATE_LIMITED --> [*]: LoginFailure
    FAILED --> [*]: LoginFailure
    IP_DENIED --> [*]: LoginFailure
    SSO_REDIRECT --> [*]: SSORedirect
    ORG_SELECTION --> [*]: OrgSelectionChallenge
    MFA_ENROLLMENT --> [*]: MFAEnrollmentRequired
    MFA_CHALLENGE --> [*]: MFAChallenge
    SERVICE_UNAVAILABLE --> [*]: LoginFailure
    SUCCESS --> [*]: LoginSuccess
```

## State Descriptions

### Terminal States (Responses)

| State | Response Type | Description |
|-------|--------------|-------------|
| SUCCESS | `LoginSuccess` | Full authentication complete, tokens issued |
| FAILED | `LoginFailure` | Authentication failed (generic message) |
| RATE_LIMITED | `LoginFailure` | Too many attempts, must wait |
| IP_DENIED | `LoginFailure` | Client IP not in org whitelist |
| SSO_REDIRECT | `SSORedirect` | Must complete auth via SSO provider |
| ORG_SELECTION | `OrgSelectionChallenge` | Must select organization |
| MFA_CHALLENGE | `MFAChallenge` | Must provide MFA code |
| MFA_ENROLLMENT | `MFAEnrollmentRequired` | Must enroll MFA device |
| SERVICE_UNAVAILABLE | `LoginFailure` | System error, retry later |

### Intermediate States

| State | Description |
|-------|-------------|
| INITIAL | Request received, preprocessing |
| CONTEXT_INFERENCE | Determining D2C vs B2B from domain |
| D2C_FLOW | Direct-to-consumer path |
| B2B_SINGLE | Single organization match |
| B2B_MULTI | Multiple organization matches |
| IP_CHECK | Validating client IP for B2B |
| PASSWORD_VERIFY | Checking credentials |
| MFA_CHECK | Determining if MFA is needed |
| MFA_VERIFY | Validating MFA code |

## Flow Examples

### Example 1: D2C Success

```
INITIAL → CONTEXT_INFERENCE → D2C_FLOW → PASSWORD_VERIFY → MFA_CHECK → SUCCESS
```

Request:
```graphql
login(input: {
  identifier: "john@gmail.com"
  secret: "Password123!"
})
```

Response: `LoginSuccess`

### Example 2: B2B with SSO

```
INITIAL → CONTEXT_INFERENCE → B2B_SINGLE → SSO_REDIRECT
```

Request:
```graphql
login(input: {
  identifier: "alice@acme.com"
  secret: "anything"
})
```

Response: `SSORedirect`

### Example 3: B2B with MFA (Two-Step)

**Step 1:**
```
INITIAL → CONTEXT_INFERENCE → B2B_SINGLE → IP_CHECK → PASSWORD_VERIFY → MFA_CHECK → MFA_CHALLENGE
```

Request:
```graphql
login(input: {
  identifier: "bob@techstart.io"
  secret: "SecurePass456!"
})
```

Response: `MFAChallenge` with `sessionToken`

**Step 2:**
```
INITIAL → MFA_VERIFY → SUCCESS
```

Request:
```graphql
login(input: {
  identifier: "bob@techstart.io"
  secret: "123456"
  metadata: { sessionToken: "abc..." }
})
```

Response: `LoginSuccess`

### Example 4: Multi-Org Domain (Two-Step)

**Step 1:**
```
INITIAL → CONTEXT_INFERENCE → B2B_MULTI → ORG_SELECTION
```

Request:
```graphql
login(input: {
  identifier: "contractor@shared-domain.com"
  secret: "Contractor123!"
})
```

Response: `OrgSelectionChallenge` with organization list

**Step 2:**
```
INITIAL → CONTEXT_INFERENCE → B2B_SINGLE → IP_CHECK → PASSWORD_VERIFY → MFA_CHECK → SUCCESS
```

Request:
```graphql
login(input: {
  identifier: "contractor@shared-domain.com"
  secret: "Contractor123!"
  metadata: { selectedOrgId: "org-uuid-here" }
})
```

Response: `LoginSuccess`

## Session Token Lifecycle

```mermaid
sequenceDiagram
    participant Client
    participant Server
    participant DB
    
    Client->>Server: Login (password)
    Server->>DB: Verify password
    DB-->>Server: Valid
    Server->>DB: Create MFA challenge
    Note over DB: sessionToken, expires_at, attempts=0
    DB-->>Server: Challenge created
    Server-->>Client: MFAChallenge (sessionToken)
    
    Client->>Server: Login (MFA code, sessionToken)
    Server->>DB: Get challenge by token
    DB-->>Server: Challenge
    alt Challenge valid
        Server->>DB: Verify code
        alt Code valid
            Server->>DB: Mark challenge used
            Server-->>Client: LoginSuccess
        else Code invalid, attempts < max
            Server->>DB: Increment attempts
            Server-->>Client: LoginFailure (retry)
        else Code invalid, attempts >= max
            Server-->>Client: LoginFailure (expired)
        end
    else Challenge expired/used
        Server-->>Client: LoginFailure (expired)
    end
```

## Error Handling

### All Failures Return Generic Message

```
"The credentials provided are invalid."
```

This covers:
- User not found
- Wrong password
- Account locked
- Account inactive
- Invalid MFA code

### Rate Limiting Response

```json
{
  "code": "RATE_LIMITED",
  "message": "Too many login attempts. Please try again later.",
  "retryAfter": 900
}
```

### Service Unavailable

```json
{
  "code": "SERVICE_UNAVAILABLE",
  "message": "Authentication service is temporarily unavailable.",
  "retryAfter": 60
}
```

## Timeouts

| Operation | Timeout |
|-----------|---------|
| Session token (org selection) | 5 minutes |
| MFA challenge | 5 minutes |
| Account lockout | 15 minutes |
| Access token | 60 minutes |
| Refresh token | 30 days |

## Correlation ID Flow

```mermaid
flowchart LR
    subgraph Request
        A[Client] -->|X-Correlation-ID| B[Middleware]
        B -->|request.state| C[Resolver]
        C -->|param| D[AuthService]
    end
    
    subgraph Logging
        D -->|log| E[Login Attempt]
        D -->|log| F[Error Log]
    end
    
    subgraph Response
        D -->|result| C
        C -->|GraphQL| B
        B -->|X-Correlation-ID| A
    end
```

Every response includes the correlation ID for debugging:

```json
{
  "correlationId": "a1b2c3d4e5f6...",
  "timestamp": "2024-01-14T12:00:00Z",
  ...
}
```
