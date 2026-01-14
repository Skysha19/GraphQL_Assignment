# Prometheus Metrics Guide

This document explains how to use Prometheus metrics with the GraphQL Login Service.

## What is Prometheus?

**Prometheus** is an open-source monitoring system that collects metrics from your application. It helps you answer questions like:
- How many login attempts succeeded vs failed?
- What's the average login response time?
- Are we getting rate limited often?
- How many MFA challenges are we issuing?

## Quick Start

### 1. View Metrics

Your service automatically exposes metrics at:
```
http://localhost:8000/metrics
```

Open this URL in your browser to see raw metrics output like:
```
# HELP auth_login_attempts_total Total number of login attempts
# TYPE auth_login_attempts_total counter
auth_login_attempts_total{context="d2c",error_code="",status="success"} 42.0
auth_login_attempts_total{context="b2b_single",error_code="",status="success"} 15.0
auth_login_attempts_total{context="d2c",error_code="invalid_credentials",status="failure"} 3.0
```

### 2. Understanding Metrics

The service tracks these key metrics:

#### **Login Metrics**

| Metric | Type | Description |
|--------|------|-------------|
| `auth_login_attempts_total` | Counter | Total login attempts by status/context |
| `auth_login_duration_seconds` | Histogram | Request latency (P50, P95, P99) |

**Example Questions:**
- How many successful logins? → `auth_login_attempts_total{status="success"}`
- What's P95 latency? → `auth_login_duration_seconds{quantile="0.95"}`

#### **MFA Metrics**

| Metric | Type | Description |
|--------|------|-------------|
| `auth_mfa_challenges_total` | Counter | MFA challenges issued by type |
| `auth_mfa_verifications_total` | Counter | MFA verification attempts |
| `auth_active_mfa_challenges` | Gauge | Currently pending MFA challenges |

#### **Security Metrics**

| Metric | Type | Description |
|--------|------|-------------|
| `auth_rate_limit_hits_total` | Counter | Rate limit violations |
| `auth_account_lockouts_total` | Counter | Account lockouts |
| `auth_ip_restrictions_total` | Counter | IP whitelist blocks |

#### **Organization Metrics**

| Metric | Type | Description |
|--------|------|-------------|
| `auth_org_selection_challenges_total` | Counter | Multi-org selections |
| `auth_sso_redirects_total` | Counter | SSO redirects by provider |

### 3. Using Metrics in Code

The metrics are automatically recorded throughout the authentication flow. You can also add custom tracking:

```python
from app.metrics import metrics

# Record a login attempt
metrics.record_login_attempt(
    status="success",
    context="d2c",
    error_code=None
)

# Record MFA challenge
metrics.record_mfa_challenge(challenge_type="totp")

# Record rate limit hit
metrics.record_rate_limit_hit(identifier_type="email")

# Time an operation
with metrics.db_query_duration_seconds.labels(operation="user_lookup").time():
    user = await get_user(db, email)
```

## Setting Up Prometheus (Optional)

If you want to **visualize** metrics over time, set up Prometheus server:

### Step 1: Install Prometheus

**macOS:**
```bash
brew install prometheus
```

**Linux:**
```bash
wget https://github.com/prometheus/prometheus/releases/download/v2.45.0/prometheus-2.45.0.linux-amd64.tar.gz
tar xvf prometheus-2.45.0.linux-amd64.tar.gz
cd prometheus-2.45.0.linux-amd64
```

**Windows:**
Download from https://prometheus.io/download/

### Step 2: Configure Prometheus

Create `prometheus.yml`:
```yaml
global:
  scrape_interval: 15s  # How often to scrape metrics

scrape_configs:
  - job_name: 'auth-service'
    static_configs:
      - targets: ['localhost:8000']
    metrics_path: '/metrics'
```

### Step 3: Run Prometheus

```bash
prometheus --config.file=prometheus.yml
```

Open Prometheus UI at `http://localhost:9090`

### Step 4: Query Metrics

In the Prometheus UI, try these queries:

**Login success rate:**
```promql
rate(auth_login_attempts_total{status="success"}[5m])
```

**P95 latency:**
```promql
histogram_quantile(0.95, rate(auth_login_duration_seconds_bucket[5m]))
```

**Failed login rate:**
```promql
rate(auth_login_attempts_total{status="failure"}[5m])
```

## Setting Up Grafana (Optional)

For beautiful dashboards, add Grafana:

### Step 1: Install Grafana

**macOS:**
```bash
brew install grafana
brew services start grafana
```

**Docker:**
```bash
docker run -d -p 3000:3000 grafana/grafana
```

### Step 2: Add Prometheus Data Source

1. Open Grafana at `http://localhost:3000` (default: admin/admin)
2. Go to Configuration → Data Sources
3. Add Prometheus data source
4. URL: `http://localhost:9090`
5. Click "Save & Test"

### Step 3: Create Dashboard

Import our pre-built dashboard:

1. Go to Dashboards → Import
2. Upload `docs/grafana-dashboard.json` (if we create one)
3. Or create custom panels:

**Login Success Rate Panel:**
```promql
sum(rate(auth_login_attempts_total{status="success"}[5m]))
```

**Login Latency Panel:**
```promql
histogram_quantile(0.95, sum(rate(auth_login_duration_seconds_bucket[5m])) by (le))
```

**MFA Challenge Types Panel (Pie Chart):**
```promql
auth_mfa_challenges_total
```

## Common Use Cases

### Monitor Login Performance

**Query:** What's my current P95 latency?
```promql
histogram_quantile(0.95, rate(auth_login_duration_seconds_bucket[5m]))
```

**Alert:** Alert if P95 > 300ms
```yaml
- alert: HighLoginLatency
  expr: histogram_quantile(0.95, rate(auth_login_duration_seconds_bucket[5m])) > 0.3
  for: 5m
  annotations:
    summary: "Login latency is above 300ms"
```

### Track Failed Logins

**Query:** Failed login rate per minute
```promql
rate(auth_login_attempts_total{status="failure"}[1m]) * 60
```

**Alert:** Alert on high failure rate
```yaml
- alert: HighFailureRate
  expr: rate(auth_login_attempts_total{status="failure"}[5m]) > 10
  annotations:
    summary: "More than 10 failed logins per second"
```

### Monitor Rate Limiting

**Query:** Rate limit hits
```promql
rate(auth_rate_limit_hits_total[5m])
```

### Track MFA Usage

**Query:** MFA challenges by type
```promql
sum by (challenge_type) (auth_mfa_challenges_total)
```

## Disabling Metrics

If you don't need metrics, disable them in `.env`:
```bash
ENABLE_METRICS=false
```

## Production Recommendations

1. **Set up retention policy** - Prometheus stores metrics for 15 days by default
2. **Configure alerting** - Use Alertmanager for notifications
3. **Use remote storage** - For long-term metrics storage
4. **Secure metrics endpoint** - Add authentication in production
5. **Set up dashboards** - Create Grafana dashboards for your team

## Metric Types Explained

### Counter
Cumulative value that only increases (e.g., total login attempts)
```promql
auth_login_attempts_total
```

### Histogram
Buckets of observations (e.g., request latency)
```promql
auth_login_duration_seconds
```
Automatically provides:
- `_count` - Total observations
- `_sum` - Sum of all observations
- `_bucket` - Cumulative counts per bucket

### Gauge
Value that can go up or down (e.g., active sessions)
```promql
auth_active_sessions
```

## Example Dashboard Panels

### 1. Login Success/Failure Rate
```promql
sum by (status) (rate(auth_login_attempts_total[5m]))
```
**Visualization:** Time series line chart

### 2. Login Latency Percentiles
```promql
histogram_quantile(0.50, rate(auth_login_duration_seconds_bucket[5m]))  # P50
histogram_quantile(0.95, rate(auth_login_duration_seconds_bucket[5m]))  # P95
histogram_quantile(0.99, rate(auth_login_duration_seconds_bucket[5m]))  # P99
```
**Visualization:** Multi-line graph

### 3. MFA Challenge Distribution
```promql
sum by (challenge_type) (auth_mfa_challenges_total)
```
**Visualization:** Pie chart

### 4. Rate Limit Events
```promql
increase(auth_rate_limit_hits_total[1h])
```
**Visualization:** Single stat with trend

### 5. Active Sessions
```promql
auth_active_sessions
```
**Visualization:** Gauge

## Troubleshooting

**Metrics not showing up?**
- Check if `ENABLE_METRICS=true` in config
- Visit `/metrics` endpoint to verify metrics are exposed
- Check logs for errors

**Prometheus can't scrape?**
- Verify your service is running on port 8000
- Check `prometheus.yml` configuration
- Look at Prometheus targets: `http://localhost:9090/targets`

**High cardinality warning?**
- Avoid using user IDs or emails as labels
- Use aggregated dimensions (status, context) instead

## Resources

- [Prometheus Documentation](https://prometheus.io/docs/)
- [Grafana Documentation](https://grafana.com/docs/)
- [PromQL Tutorial](https://prometheus.io/docs/prometheus/latest/querying/basics/)
