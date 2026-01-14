# Production Enhancements

This document describes the production-ready features added to the GraphQL Login Service.

## Overview

The following enhancements have been added to make the service production-ready:

1. **Pydantic Settings** - Type-safe configuration with validation
2. **Structured Logging** - JSON logs with correlation IDs
3. **Prometheus Metrics** - Performance monitoring and alerting
4. **Alembic Migrations** - Database version control

---

## 1. Pydantic Settings

### What Changed
Replaced manual environment variable parsing with Pydantic Settings for type-safe configuration.

### Benefits
- ✅ Automatic type validation
- ✅ Clear error messages for invalid config
- ✅ Auto-completion in IDEs
- ✅ Documentation of all settings
- ✅ Validation rules (e.g., SECRET_KEY must be 32+ characters)

### Usage

**Set environment variables:**
```bash
export SECRET_KEY="your-super-secret-key-at-least-32-chars-long"
export JWT_EXPIRY_MINUTES=60
export LOG_LEVEL=INFO
```

**Access in code:**
```python
from app.config import get_settings

settings = get_settings()
print(settings.DATABASE_URL)
print(settings.MAX_LOGIN_ATTEMPTS)
```

### Configuration Reference

See `app/config.py` for all available settings. Key settings:

| Setting | Default | Description |
|---------|---------|-------------|
| `DATABASE_URL` | SQLite local | Database connection string |
| `SECRET_KEY` | dev-key | JWT signing key (MUST CHANGE!) |
| `JWT_EXPIRY_MINUTES` | 60 | Token lifetime (1-1440) |
| `MAX_LOGIN_ATTEMPTS` | 5 | Failed attempts before lockout |
| `LOG_LEVEL` | INFO | Logging verbosity |
| `ENABLE_METRICS` | true | Enable Prometheus metrics |

---

## 2. Structured Logging

### What Changed
Replaced `print()` statements with `structlog` for structured, searchable logs.

### Benefits
- ✅ Machine-readable JSON logs (production)
- ✅ Human-readable colored logs (development)
- ✅ Automatic correlation ID tracking
- ✅ Contextual data in every log
- ✅ Easy to search and filter

### Development Mode (Colored Console)
```bash
LOG_JSON=false uvicorn app.main:app --reload
```

**Output:**
```
2024-01-14 12:00:00 [info     ] service_starting           message=Starting GraphQL Login Service
2024-01-14 12:00:01 [info     ] database_initialized       message=Database initialized successfully
2024-01-14 12:00:05 [info     ] login_success              correlation_id=a1b2c3d4 user_id=user-123 context=d2c
```

### Production Mode (JSON)
```bash
LOG_JSON=true uvicorn app.main:app
```

**Output:**
```json
{"event": "login_success", "correlation_id": "a1b2c3d4", "user_id": "user-123", "context": "d2c", "timestamp": "2024-01-14T12:00:05Z", "level": "info"}
```

### Usage in Code

```python
from app.logger import get_logger

logger = get_logger(__name__)

# Simple log
logger.info("user_registered", user_id="123")

# With context
logger.info("login_attempt", 
           email="user@example.com",
           ip_address="1.2.3.4",
           correlation_id=correlation_id)

# Errors with exception info
try:
    result = await dangerous_operation()
except Exception as e:
    logger.error("operation_failed", 
                error=str(e),
                exc_info=True)  # Includes stack trace
```

### Log Levels

| Level | When to Use |
|-------|-------------|
| `DEBUG` | Detailed debugging (MFA codes, etc.) |
| `INFO` | Normal operations (logins, registrations) |
| `WARNING` | Recoverable issues (failed logins) |
| `ERROR` | Errors requiring attention |
| `CRITICAL` | Service-wide failures |

**Set level:**
```bash
export LOG_LEVEL=DEBUG  # For development
export LOG_LEVEL=WARNING  # For production
```

### Searching Logs

**JSON logs can be easily searched:**
```bash
# Find all failed logins
cat app.log | jq 'select(.event == "login_failure")'

# Find specific correlation ID
cat app.log | jq 'select(.correlation_id == "a1b2c3d4")'

# Count events by type
cat app.log | jq -r '.event' | sort | uniq -c
```

**Or use log aggregation tools:**
- **ELK Stack** (Elasticsearch, Logstash, Kibana)
- **Datadog**
- **Splunk**
- **CloudWatch Logs** (AWS)

---

## 3. Prometheus Metrics

### What Changed
Added Prometheus metrics collection for monitoring and alerting.

### Benefits
- ✅ Track P50/P95/P99 latency
- ✅ Monitor success/failure rates
- ✅ Alert on anomalies
- ✅ Visualize trends in Grafana
- ✅ Debug performance issues

### Quick Start

**1. View metrics:**
```bash
curl http://localhost:8000/metrics
```

**2. Start your service:**
```bash
uvicorn app.main:app --reload
```

**3. Make some login requests**

**4. Check metrics:**
```
# Login attempts
auth_login_attempts_total{context="d2c",status="success"} 42

# P95 latency
auth_login_duration_seconds{quantile="0.95"} 0.15

# Rate limits
auth_rate_limit_hits_total 3
```

### Available Metrics

**Performance:**
- `auth_login_duration_seconds` - Request latency histogram
- `auth_db_query_duration_seconds` - Database query latency

**Business:**
- `auth_login_attempts_total{status, context, error_code}` - Login attempts
- `auth_mfa_challenges_total{challenge_type}` - MFA challenges
- `auth_sso_redirects_total{provider}` - SSO redirects
- `auth_org_selection_challenges_total` - Multi-org selections

**Security:**
- `auth_rate_limit_hits_total` - Rate limit violations
- `auth_account_lockouts_total` - Account lockouts
- `auth_ip_restrictions_total` - IP blocks

**State:**
- `auth_active_sessions` - Current active sessions
- `auth_active_mfa_challenges` - Pending MFA challenges

### Setting Up Monitoring

See [docs/METRICS.md](./METRICS.md) for detailed Prometheus and Grafana setup.

**Quick Prometheus setup:**
```yaml
# prometheus.yml
scrape_configs:
  - job_name: 'auth-service'
    static_configs:
      - targets: ['localhost:8000']
    metrics_path: '/metrics'
```

```bash
prometheus --config.file=prometheus.yml
# Open http://localhost:9090
```

### Example Queries

```promql
# Login success rate
rate(auth_login_attempts_total{status="success"}[5m])

# P95 latency
histogram_quantile(0.95, rate(auth_login_duration_seconds_bucket[5m]))

# Failed login percentage
rate(auth_login_attempts_total{status="failure"}[5m]) 
/ 
rate(auth_login_attempts_total[5m])
```

### Disabling Metrics

```bash
export ENABLE_METRICS=false
```

---

## 4. Alembic Migrations

### What Changed
Configured Alembic to track database schema changes.

### Benefits
- ✅ Version control for database schema
- ✅ Rollback support
- ✅ Team collaboration
- ✅ Production deployments

### Usage

**Create a new migration:**
```bash
alembic revision --autogenerate -m "Add user preferences table"
```

**Apply migrations:**
```bash
alembic upgrade head
```

**Rollback one migration:**
```bash
alembic downgrade -1
```

**View migration history:**
```bash
alembic history
```

**Check current version:**
```bash
alembic current
```

### Migration Workflow

**1. Make model changes:**
```python
# app/models/user.py
class User(Base):
    # ... existing fields ...
    phone_number: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
```

**2. Generate migration:**
```bash
alembic revision --autogenerate -m "Add phone_number to users"
```

**3. Review migration file:**
```python
# alembic/versions/abc123_add_phone_number.py
def upgrade():
    op.add_column('users', sa.Column('phone_number', sa.String(20), nullable=True))

def downgrade():
    op.drop_column('users', 'phone_number')
```

**4. Apply migration:**
```bash
alembic upgrade head
```

### Production Deployment

**In your deployment script:**
```bash
#!/bin/bash
# Pull latest code
git pull

# Install dependencies
pip install -r requirements.txt

# Run migrations
alembic upgrade head

# Restart service
systemctl restart auth-service
```

---

## Installation

**Install new dependencies:**
```bash
pip install -r requirements.txt
```

**New packages:**
- `pydantic-settings>=2.0.0` - Settings management
- `structlog>=23.1.0` - Structured logging
- `prometheus-client>=0.19.0` - Metrics collection

---

## Migration Guide

### From Old Config to Pydantic Settings

**Before:**
```python
import os
DATABASE_URL = os.getenv("DATABASE_URL", "default")
```

**After:**
```python
from app.config import get_settings
settings = get_settings()
DATABASE_URL = settings.DATABASE_URL
```

### From print() to Logging

**Before:**
```python
print(f"User {user_id} logged in")
```

**After:**
```python
from app.logger import get_logger
logger = get_logger(__name__)
logger.info("user_logged_in", user_id=user_id)
```

### Adding Metrics

**Before:**
```python
result = await auth_service.authenticate(...)
```

**After:**
```python
from app.metrics import metrics

with metrics.login_duration_seconds.labels(context="d2c").time():
    result = await auth_service.authenticate(...)

metrics.record_login_attempt(status="success", context="d2c")
```

---

## Troubleshooting

### Import Errors

**Issue:** `ModuleNotFoundError: No module named 'pydantic_settings'`

**Solution:**
```bash
pip install -r requirements.txt
```

### Config Validation Errors

**Issue:** `ValidationError: SECRET_KEY must be at least 32 characters`

**Solution:**
```bash
export SECRET_KEY="a-proper-secret-key-that-is-long-enough-for-production-use"
```

### Logs Not Showing

**Issue:** No logs appearing

**Solution:**
```bash
# Check log level
export LOG_LEVEL=DEBUG

# Check that logging is configured
from app.logger import get_logger
logger = get_logger(__name__)
logger.info("test")
```

### Metrics Endpoint 404

**Issue:** `/metrics` returns 404

**Solution:**
```bash
# Enable metrics
export ENABLE_METRICS=true

# Restart service
uvicorn app.main:app --reload
```

---

## Best Practices

### Configuration
- ✅ Use `.env` for local development
- ✅ Use environment variables in production
- ✅ Never commit `.env` to git
- ✅ Validate required settings at startup

### Logging
- ✅ Use structured fields, not string interpolation
- ✅ Include correlation IDs in all logs
- ✅ Log user actions (login, logout, etc.)
- ✅ Never log passwords or secrets
- ✅ Use appropriate log levels

### Metrics
- ✅ Track business metrics (logins, signups)
- ✅ Track performance metrics (latency, errors)
- ✅ Set up alerts for critical metrics
- ✅ Review metrics regularly
- ✅ Avoid high-cardinality labels (no user IDs!)

### Migrations
- ✅ Always review auto-generated migrations
- ✅ Test migrations on staging first
- ✅ Include up and down migrations
- ✅ Back up database before migrations
- ✅ Document breaking changes

---

## Next Steps

1. **Set up monitoring dashboard** - Create Grafana dashboards
2. **Configure alerting** - Set up Prometheus alerts
3. **Log aggregation** - Ship logs to ELK/Datadog
4. **Performance testing** - Load test with metrics
5. **Documentation** - Add runbooks for common issues

---

## Resources

- [Pydantic Settings Docs](https://docs.pydantic.dev/latest/concepts/pydantic_settings/)
- [Structlog Documentation](https://www.structlog.org/)
- [Prometheus Documentation](https://prometheus.io/docs/)
- [Alembic Tutorial](https://alembic.sqlalchemy.org/en/latest/tutorial.html)
