# Security Testing Framework

**TimeStamps Backend - Comprehensive Security Testing Setup**

This directory contains all security testing tools, configurations, and documentation for the TimeStamps backend API.

---

## Overview

This security testing framework validates all security fixes (F1-F7) and ensures the application meets security standards before production deployment.

### Components

1. **Pytest Security Tests** - Automated unit/integration tests
2. **OWASP ZAP Scanner** - Automated vulnerability scanning
3. **SQLMap Tests** - SQL injection testing
4. **Security Metrics** - Real-time security monitoring
5. **CI/CD Pipeline** - GitHub Actions security gates

---

## Quick Start

### 1. Run All Security Tests

```bash
# From project root
./security/run-all-security-tests.sh
```

This will run:
- Pytest security tests
- OWASP ZAP baseline scan
- SQLMap tests
- Dependency scanning

### 2. Run Individual Test Suites

**Pytest Tests:**
```bash
cd zeitralle/backend
pytest tests/security/ -v
```

**OWASP ZAP Scan:**
```bash
./security/run-zap-scan.sh --type baseline
```

**SQLMap Tests:**
```bash
./security/sqlmap-test.sh --token "your_jwt_token"
```

---

## Directory Structure

```
security/
├── README.md                    # This file
├── zap-config.yml              # OWASP ZAP configuration
├── run-zap-scan.sh            # ZAP scan runner script
├── sqlmap-test.sh             # SQLMap test script
├── run-all-security-tests.sh  # Master test runner
└── reports/                    # Generated reports (gitignored)
    ├── zap-report.html
    ├── zap-report.json
    ├── sqlmap-output/
    └── pytest-coverage.xml
```

---

## Test Coverage

### F1: JWT Authentication

**Pytest Tests:** `test_jwt_auth.py`

- ✓ Request without token → 401
- ✓ Invalid token → 401
- ✓ Expired token → 401
- ✓ Token without tenant_id → 401
- ✓ Valid token → 200
- ✓ Security headers present

**Tools:** pytest, manual testing

### F2: Tenant Isolation (RLS)

**Pytest Tests:** `test_rls_isolation.py`

- ✓ User A cannot see User B's data
- ✓ Tenant A cannot see Tenant B's data
- ✓ RLS policies enforced
- ✓ Cross-tenant access blocked

**Tools:** pytest, database integration tests

### F3: Timestamp Manipulation

**Pytest Tests:** `test_timestamp_manipulation.py`

- ✓ Client timestamp ignored
- ✓ Server time used
- ✓ Rounding calculated server-side
- ✓ Backdating prevented

**Tools:** pytest, manual testing

### F4: Rate Limiting

**Pytest Tests:** `test_rate_limiting.py`

- ✓ 11th request → 429
- ✓ Rate limit resets
- ✓ Per-IP limiting
- ✓ Different limits per endpoint

**Tools:** pytest, OWASP ZAP

### F5: Input Validation

**Pytest Tests:** `test_input_validation.py`

- ✓ XSS payloads sanitized
- ✓ SQL injection blocked
- ✓ Invalid UUIDs rejected
- ✓ GPS consent enforced

**Tools:** pytest, OWASP ZAP, SQLMap

### F6: GPS Privacy (GDPR)

**Pytest Tests:** `test_input_validation.py`

- ✓ GPS without consent → 400
- ✓ GPS without purpose → 400
- ✓ Consent properly tracked

**Tools:** pytest, manual testing

### F7: Audit Logging

**Manual Tests:** See checklist

- ✓ All actions logged
- ✓ Audit logs immutable
- ✓ Logs contain required fields

**Tools:** Manual database queries, monitoring

---

## Automated Testing (CI/CD)

### GitHub Actions Pipeline

Pipeline runs on every PR and push to main/develop.

**Jobs:**
1. `pytest-security` - Run all pytest security tests
2. `dependency-scan` - Check for vulnerable dependencies
3. `zap-scan` - OWASP ZAP baseline scan
4. `code-quality` - Bandit, Ruff, MyPy
5. `secrets-scan` - TruffleHog, Gitleaks
6. `security-gate` - Block PR if critical issues found

**Configuration:** `.github/workflows/security-tests.yml`

### Running Locally

```bash
# Simulate CI pipeline locally
act -j pytest-security  # Requires 'act' tool
```

---

## Tools & Dependencies

### Required

- **Python 3.11+** - Runtime
- **pytest** - Test framework
- **Docker** - For OWASP ZAP container
- **curl** - For API testing

### Optional

- **sqlmap** - SQL injection testing
- **jq** - JSON parsing for reports
- **Prometheus** - Metrics collection
- **Grafana** - Metrics visualization

### Installation

```bash
# Python dependencies
pip install -r zeitralle/backend/requirements.txt
pip install pytest pytest-cov pytest-asyncio

# OWASP ZAP (via Docker)
docker pull owasp/zap2docker-stable

# SQLMap
pip install sqlmap
# or
sudo apt install sqlmap
```

---

## Configuration

### Environment Variables

Required for running tests:

```bash
export JWT_SECRET="your_test_secret_key"
export JWT_ALGORITHM="HS256"
export DATABASE_URL="postgresql://user:pass@localhost/zeitralle_test"
```

### Test Database Setup

```bash
# Create test database
createdb zeitralle_test

# Run migrations
cd zeitralle/backend
alembic upgrade head
```

---

## Reports

### Pytest Coverage Report

```bash
pytest tests/security/ --cov=app --cov-report=html
open htmlcov/index.html
```

### OWASP ZAP Reports

Located in `security/reports/`:
- `zap-report.html` - Human-readable report
- `zap-report.json` - Machine-readable report
- `zap-report.md` - Markdown summary

### SQLMap Reports

Located in `security/reports/sqlmap-output/`:
- Contains detailed scan logs
- SQL injection findings (should be none!)

---

## Security Checklist

Before production deployment, complete:

**Checklist:** `zeitralle/docs/security/SECURITY_TESTING_CHECKLIST.md`

Key items:
- [ ] All pytest tests pass
- [ ] OWASP ZAP: 0 critical/high findings
- [ ] SQLMap: 0 SQL injection vulnerabilities
- [ ] Dependency scan: No critical CVEs
- [ ] Secrets scan: No leaked credentials
- [ ] Manual tests completed
- [ ] Security review sign-off

---

## Troubleshooting

### Tests Failing

**Issue:** `pytest tests/security/ -v` fails

**Solution:**
1. Check database is running: `pg_isready`
2. Verify environment variables are set
3. Check JWT_SECRET is correct
4. Review test logs for specific failures

### ZAP Scan Errors

**Issue:** `run-zap-scan.sh` fails to connect

**Solution:**
1. Ensure backend is running: `curl http://localhost:8000/health`
2. Check Docker is installed: `docker --version`
3. Pull latest ZAP image: `docker pull owasp/zap2docker-stable`
4. Check firewall/network settings

### SQLMap False Positives

**Issue:** SQLMap reports vulnerabilities that don't exist

**Solution:**
- Check if it's detecting rate limiting (429) as injection
- Verify error messages don't contain database details
- Review SQLMap output carefully - it often misidentifies validation errors

---

## Best Practices

### Before Each Release

1. Run full security test suite
2. Review all reports
3. Update security documentation
4. Complete security checklist
5. Get security review sign-off

### Regular Security Audits

- **Weekly:** Review security metrics dashboard
- **Monthly:** Run full OWASP ZAP scan
- **Quarterly:** External penetration test
- **Yearly:** Security architecture review

### Security Metrics Monitoring

Access security metrics:

```bash
# Prometheus metrics
curl http://localhost:8000/metrics/prometheus

# Security events
curl http://localhost:8000/metrics/security/events
```

Set up alerts for:
- Failed authentication spikes
- Rate limit violations
- Suspicious activity patterns
- Cross-tenant access attempts

---

## Documentation

- **Security Checklist:** `docs/security/SECURITY_TESTING_CHECKLIST.md`
- **Pentest Guide:** `docs/security/PENTEST_GUIDE.md`
- **Security Fixes:** See git commit `e1a1a75`

---

## Support

For security issues:

- **Email:** security@example.com
- **Bug Bounty:** See `PENTEST_GUIDE.md`
- **GitHub Issues:** Use `[SECURITY]` prefix

---

## License

Security testing framework is part of TimeStamps backend project.

**IMPORTANT:** Do not share test credentials or secrets publicly.

---

Last Updated: 2025-11-19
