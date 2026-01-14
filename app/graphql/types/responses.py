import strawberry
from datetime import datetime
from typing import List, Optional, Union
from enum import Enum


@strawberry.enum
class LoginErrorCode(Enum):
    INVALID_CREDENTIALS = "INVALID_CREDENTIALS"
    RATE_LIMITED = "RATE_LIMITED"
    IP_RESTRICTED = "IP_RESTRICTED"
    SERVICE_UNAVAILABLE = "SERVICE_UNAVAILABLE"
    SESSION_EXPIRED = "SESSION_EXPIRED"


@strawberry.enum
class MFAChallengeType(Enum):
    TOTP = "TOTP"
    SMS = "SMS"
    EMAIL = "EMAIL"


@strawberry.interface
class LoginResponse:
    correlation_id: str = strawberry.field()
    timestamp: datetime = strawberry.field()


@strawberry.type
class UserContext:
    user_id: str
    email: str
    is_b2b: bool
    organization_id: Optional[str] = None
    organization_name: Optional[str] = None


@strawberry.type
class LoginSuccess(LoginResponse):
    correlation_id: str
    timestamp: datetime
    access_token: str = strawberry.field()
    refresh_token: str = strawberry.field()
    expires_in: int = strawberry.field()
    user_context: UserContext = strawberry.field()


@strawberry.type
class MFAChallenge(LoginResponse):
    correlation_id: str
    timestamp: datetime
    challenge_type: MFAChallengeType = strawberry.field()
    session_token: str = strawberry.field()
    masked_destination: Optional[str] = strawberry.field(default=None)


@strawberry.type
class SSORedirect(LoginResponse):
    correlation_id: str
    timestamp: datetime
    redirect_url: str = strawberry.field()
    provider: str = strawberry.field()


@strawberry.type
class MaskedOrganization:
    id: str = strawberry.field()
    display_name: str = strawberry.field()


@strawberry.type
class OrgSelectionChallenge(LoginResponse):
    correlation_id: str
    timestamp: datetime
    organizations: List[MaskedOrganization] = strawberry.field()
    session_token: str = strawberry.field()


@strawberry.type
class MFAEnrollmentRequired(LoginResponse):
    correlation_id: str
    timestamp: datetime
    enrollment_url: str = strawberry.field()
    session_token: str = strawberry.field()


@strawberry.type
class LoginFailure(LoginResponse):
    correlation_id: str
    timestamp: datetime
    code: LoginErrorCode = strawberry.field()
    message: str = strawberry.field()
    retry_after: Optional[int] = strawberry.field(default=None)


LoginResult = strawberry.union(
    "LoginResult",
    types=[
        LoginSuccess,
        MFAChallenge,
        SSORedirect,
        OrgSelectionChallenge,
        MFAEnrollmentRequired,
        LoginFailure,
    ],
)
