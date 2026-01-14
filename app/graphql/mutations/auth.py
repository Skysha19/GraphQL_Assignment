import strawberry
from datetime import datetime
from typing import Optional
from strawberry.types import Info

from app.graphql.types.inputs import LoginInput, LoginMetadataInput
from app.graphql.types.responses import (
    LoginResult,
    LoginSuccess,
    MFAChallenge,
    SSORedirect,
    OrgSelectionChallenge,
    MFAEnrollmentRequired,
    LoginFailure,
    LoginErrorCode,
    MFAChallengeType,
    UserContext,
    MaskedOrganization,
)
from app.services.auth_service import (
    auth_service,
    LoginMetadata,
    SuccessResult,
    MFAChallengeResult,
    SSORedirectResult,
    OrgSelectionResult,
    MFAEnrollmentResult,
    FailureResult,
)
from app.services.security import security_service
from app.database import async_session_maker
from app.logger import get_logger
from app.metrics import metrics

logger = get_logger(__name__)


@strawberry.type
class AuthMutation:
    @strawberry.mutation
    async def login(
        self,
        input: LoginInput,
        info: Info,
    ) -> LoginResult:
        correlation_id = security_service.generate_correlation_id()
        
        metadata = None
        if input.metadata:
            metadata = LoginMetadata(
                client_ip=input.metadata.client_ip,
                user_agent=input.metadata.user_agent,
                mfa_code=input.metadata.mfa_code,
                selected_org_id=input.metadata.selected_org_id,
                session_token=input.metadata.session_token,
            )
        
        async with async_session_maker() as db:
            try:
                with metrics.login_duration_seconds.labels(
                    context="unknown",
                    outcome="processing"
                ).time():
                    result = await auth_service.authenticate(
                        db=db,
                        identifier=input.identifier,
                        secret=input.secret,
                        metadata=metadata,
                        correlation_id=correlation_id,
                    )
                
                return _convert_auth_result(result, correlation_id)
                
            except Exception as e:
                logger.error("auth_error", 
                           correlation_id=correlation_id,
                           error=str(e),
                           identifier=input.identifier,
                           exc_info=True)
                
                return LoginFailure(
                    correlation_id=correlation_id,
                    timestamp=datetime.utcnow(),
                    code=LoginErrorCode.SERVICE_UNAVAILABLE,
                    message="Authentication service is temporarily unavailable.",
                    retry_after=None,
                )


def _convert_auth_result(result, correlation_id: str) -> LoginResult:
    timestamp = datetime.utcnow()
    
    if isinstance(result, SuccessResult):
        context = "b2b_single" if result.organization_id else "d2c"
        metrics.record_login_attempt(status="success", context=context)
        logger.info("login_success",
                   correlation_id=correlation_id,
                   user_id=result.user.id,
                   context=context)
        
        return LoginSuccess(
            correlation_id=correlation_id,
            timestamp=timestamp,
            access_token=result.access_token,
            refresh_token=result.refresh_token,
            expires_in=result.expires_in,
            user_context=UserContext(
                user_id=result.user.id,
                email=result.user.email,
                is_b2b=result.organization_id is not None,
                organization_id=result.organization_id,
                organization_name=None,
            ),
        )
    
    elif isinstance(result, MFAChallengeResult):
        logger.info("mfa_challenge_issued",
                   correlation_id=correlation_id,
                   challenge_type=result.device.device_type.value)
        
        return MFAChallenge(
            correlation_id=correlation_id,
            timestamp=timestamp,
            challenge_type=_convert_mfa_type(result.device.device_type),
            session_token=result.challenge.session_token,
            masked_destination=result.device.get_masked_destination(),
        )
    
    elif isinstance(result, SSORedirectResult):
        provider = result.provider
        metrics.record_sso_redirect(provider)
        logger.info("sso_redirect",
                   correlation_id=correlation_id,
                   provider=provider)
        
        return SSORedirect(
            correlation_id=correlation_id,
            timestamp=timestamp,
            redirect_url=result.redirect_url,
            provider=result.provider,
        )
    
    elif isinstance(result, OrgSelectionResult):
        metrics.record_org_selection()
        logger.info("org_selection_required",
                   correlation_id=correlation_id,
                   org_count=len(result.organizations))
        
        return OrgSelectionChallenge(
            correlation_id=correlation_id,
            timestamp=timestamp,
            organizations=[
                MaskedOrganization(id=org["id"], display_name=org["display_name"])
                for org in result.organizations
            ],
            session_token=result.session_token,
        )
    
    elif isinstance(result, MFAEnrollmentResult):
        return MFAEnrollmentRequired(
            correlation_id=correlation_id,
            timestamp=timestamp,
            enrollment_url=result.enrollment_url,
            session_token=result.session_token,
        )
    
    elif isinstance(result, FailureResult):
        metrics.record_login_attempt(
            status="failure",
            context="unknown",
            error_code=result.code
        )
        
        if result.code == "RATE_LIMITED":
            metrics.record_rate_limit_hit()
        elif result.code == "IP_RESTRICTED":
            metrics.record_ip_restriction()
        
        logger.warning("login_failure",
                      correlation_id=correlation_id,
                      error_code=result.code)
        
        return LoginFailure(
            correlation_id=correlation_id,
            timestamp=timestamp,
            code=_convert_error_code(result.code),
            message=result.message,
            retry_after=result.retry_after,
        )
    
    return LoginFailure(
        correlation_id=correlation_id,
        timestamp=timestamp,
        code=LoginErrorCode.SERVICE_UNAVAILABLE,
        message="An unexpected error occurred.",
        retry_after=None,
    )


def _convert_mfa_type(mfa_type) -> MFAChallengeType:
    from app.models.mfa import MFAType
    
    mapping = {
        MFAType.TOTP: MFAChallengeType.TOTP,
        MFAType.SMS: MFAChallengeType.SMS,
        MFAType.EMAIL: MFAChallengeType.EMAIL,
    }
    return mapping.get(mfa_type, MFAChallengeType.TOTP)


def _convert_error_code(code: str) -> LoginErrorCode:
    mapping = {
        "INVALID_CREDENTIALS": LoginErrorCode.INVALID_CREDENTIALS,
        "RATE_LIMITED": LoginErrorCode.RATE_LIMITED,
        "IP_RESTRICTED": LoginErrorCode.IP_RESTRICTED,
        "SERVICE_UNAVAILABLE": LoginErrorCode.SERVICE_UNAVAILABLE,
        "SESSION_EXPIRED": LoginErrorCode.SESSION_EXPIRED,
    }
    return mapping.get(code, LoginErrorCode.SERVICE_UNAVAILABLE)
