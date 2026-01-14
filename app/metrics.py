from prometheus_client import (
    Counter,
    Histogram,
    Gauge,
    Info,
    generate_latest,
    REGISTRY,
)
from fastapi import Response
from typing import Optional


class AuthMetrics:
    
    def __init__(self):
        self.service_info = Info(
            "auth_service",
            "Authentication service information"
        )
        self.service_info.info({
            "version": "1.0.0",
            "name": "graphql-context-aware-login"
        })
        
        self.login_attempts_total = Counter(
            "auth_login_attempts_total",
            "Total number of login attempts",
            ["status", "context", "error_code"]
        )
        
        self.login_duration_seconds = Histogram(
            "auth_login_duration_seconds",
            "Time spent processing login requests",
            ["context", "outcome"],
            buckets=[0.01, 0.05, 0.1, 0.2, 0.3, 0.5, 1.0, 2.0, 5.0]
        )
        
        self.mfa_challenges_total = Counter(
            "auth_mfa_challenges_total",
            "Total MFA challenges issued",
            ["challenge_type"]
        )
        
        self.mfa_verifications_total = Counter(
            "auth_mfa_verifications_total",
            "Total MFA verification attempts",
            ["status"]
        )
        
        self.rate_limit_hits_total = Counter(
            "auth_rate_limit_hits_total",
            "Number of rate limit violations",
            ["identifier_type"]
        )
        
        self.account_lockouts_total = Counter(
            "auth_account_lockouts_total",
            "Number of account lockouts due to failed attempts"
        )
        
        self.ip_restrictions_total = Counter(
            "auth_ip_restrictions_total",
            "Number of requests blocked by IP whitelist"
        )
        
        self.org_selection_challenges_total = Counter(
            "auth_org_selection_challenges_total",
            "Number of multi-org selection challenges"
        )
        
        self.sso_redirects_total = Counter(
            "auth_sso_redirects_total",
            "Number of SSO redirects",
            ["provider"]
        )
        
        self.active_sessions = Gauge(
            "auth_active_sessions",
            "Number of currently active sessions"
        )
        
        self.active_mfa_challenges = Gauge(
            "auth_active_mfa_challenges",
            "Number of pending MFA challenges"
        )
        
        self.db_query_duration_seconds = Histogram(
            "auth_db_query_duration_seconds",
            "Database query execution time",
            ["operation"],
            buckets=[0.001, 0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0]
        )
    
    def record_login_attempt(
        self,
        status: str,
        context: str,
        error_code: Optional[str] = None
    ) -> None:
        self.login_attempts_total.labels(
            status=status,
            context=context,
            error_code=error_code or ""
        ).inc()
    
    def record_mfa_challenge(self, challenge_type: str) -> None:
        self.mfa_challenges_total.labels(challenge_type=challenge_type).inc()
        self.active_mfa_challenges.inc()
    
    def record_mfa_verification(self, status: str) -> None:
        self.mfa_verifications_total.labels(status=status).inc()
        if status in ("success", "expired"):
            self.active_mfa_challenges.dec()
    
    def record_rate_limit_hit(self, identifier_type: str = "email") -> None:
        self.rate_limit_hits_total.labels(identifier_type=identifier_type).inc()
    
    def record_account_lockout(self) -> None:
        self.account_lockouts_total.inc()
    
    def record_ip_restriction(self) -> None:
        self.ip_restrictions_total.inc()
    
    def record_org_selection(self) -> None:
        self.org_selection_challenges_total.inc()
    
    def record_sso_redirect(self, provider: str) -> None:
        self.sso_redirects_total.labels(provider=provider).inc()


metrics = AuthMetrics()


def metrics_endpoint() -> Response:
    return Response(
        content=generate_latest(REGISTRY),
        media_type="text/plain; version=0.0.4; charset=utf-8"
    )
