import strawberry
from typing import Optional


@strawberry.input
class LoginMetadataInput:
    client_ip: Optional[str] = strawberry.field(default=None)
    user_agent: Optional[str] = strawberry.field(default=None)
    mfa_code: Optional[str] = strawberry.field(default=None)
    selected_org_id: Optional[str] = strawberry.field(default=None)
    session_token: Optional[str] = strawberry.field(default=None)


@strawberry.input
class LoginInput:
    identifier: str = strawberry.field()
    secret: str = strawberry.field()
    metadata: Optional[LoginMetadataInput] = strawberry.field(default=None)
