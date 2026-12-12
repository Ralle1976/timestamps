# Security Testing Checklist

**TimeStamps Backend - Pre-Production Security Verification**

Version: 1.0
Last Updated: 2025-11-19

This checklist must be completed and signed off before deploying to production.

---

## 1. Automated Security Tests

### 1.1 Pytest Security Tests

All pytest security tests must pass:

```bash
pytest zeitralle/backend/tests/security/ -v
```

- [ ] **JWT Authentication Tests** (`test_jwt_auth.py`)
  - [ ] Request without token returns 401
  - [ ] Invalid token returns 401
  - [ ] Expired token returns 401
  - [ ] Token without tenant_id returns 401
  - [ ] Valid token grants access (200)
  - [ ] Security headers are present
  - [ ] Request ID is generated

- [ ] **Timestamp Manipulation Tests** (`test_timestamp_manipulation.py`)
  - [ ] Client timestamp is ignored
  - [ ] Server time is used
  - [ ] Timestamps are stored in UTC
  - [ ] Rounding is calculated server-side
  - [ ] differenz_sekunden cannot be manipulated

- [ ] **Input Validation Tests** (`test_input_validation.py`)
  - [ ] XSS payloads are sanitized
  - [ ] SQL injection attempts are blocked
  - [ ] Invalid UUIDs return 422
  - [ ] GPS without consent returns 400
  - [ ] Field length limits are enforced
  - [ ] Special characters are handled safely

- [ ] **Rate Limiting Tests** (`test_rate_limiting.py`)
  - [ ] 11th request in 1min returns 429
  - [ ] Rate limit resets after window
  - [ ] Different endpoints have different limits
  - [ ] Rate limiting is per-IP

- [ ] **RLS Isolation Tests** (`test_rls_isolation.py`)
  - [ ] User A cannot see User B's data
  - [ ] Tenant A cannot see Tenant B's data
  - [ ] RLS policies are enabled
  - [ ] Admin users respect RLS boundaries

### 1.2 OWASP ZAP Scan

Run baseline security scan:

```bash
./security/run-zap-scan.sh --type baseline --ci
```

- [ ] **ZAP Baseline Scan** completed
  - [ ] 0 Critical findings
  - [ ] 0 High findings
  - [ ] Medium findings reviewed and accepted
  - [ ] Report saved in `security/reports/`

- [ ] **ZAP Full Scan** (optional but recommended)
  - [ ] Active scan completed
  - [ ] All findings reviewed
  - [ ] False positives documented

### 1.3 SQL Injection Tests

Run SQLMap tests:

```bash
./security/sqlmap-test.sh --token "your_jwt_token"
```

- [ ] **SQLMap Tests** completed
  - [ ] 0 SQL injection vulnerabilities
  - [ ] All endpoints tested
  - [ ] Parameterized queries verified

---

## 2. Manual Security Tests

### 2.1 Authentication & Authorization

- [ ] **JWT Token Validation**
  - [ ] Token must be in `Authorization: Bearer <token>` header
  - [ ] Token without Bearer prefix is rejected
  - [ ] Token in URL or query params is rejected
  - [ ] Token in cookies is rejected (unless specifically allowed)

- [ ] **Token Expiration**
  - [ ] Expired token returns 401
  - [ ] Token with future exp is rejected
  - [ ] Token expiration is enforced server-side

- [ ] **Tenant Isolation**
  - [ ] User from Tenant A cannot access Tenant B's data
  - [ ] Changing tenant_id in JWT does not bypass checks
  - [ ] RLS policies prevent cross-tenant access

- [ ] **User Isolation**
  - [ ] User A cannot see User B's time entries (same tenant)
  - [ ] User A cannot edit User B's time entries
  - [ ] User A cannot delete User B's time entries

### 2.2 Input Validation

- [ ] **XSS Prevention**
  - [ ] `<script>alert('XSS')</script>` in notiz is sanitized
  - [ ] `<img src=x onerror=alert(1)>` is sanitized
  - [ ] Event handlers (`onclick`, `onerror`) are stripped
  - [ ] JavaScript URLs (`javascript:`) are blocked

- [ ] **SQL Injection Prevention**
  - [ ] `'; DROP TABLE zeiteintraege; --` is treated as literal string
  - [ ] SQL keywords in inputs don't cause errors
  - [ ] All database queries use parameterized statements

- [ ] **UUID Validation**
  - [ ] Invalid UUID format returns 422
  - [ ] UUID v4 format is enforced
  - [ ] Empty UUID is rejected

- [ ] **GPS Data Validation**
  - [ ] GPS coordinates without consent are rejected
  - [ ] GPS coordinates without zweck are rejected
  - [ ] Invalid lat/lng values are rejected
  - [ ] GPS data is encrypted in transit (HTTPS)

### 2.3 Rate Limiting

- [ ] **Clock-In Endpoint**
  - [ ] 10 requests/min limit is enforced
  - [ ] 11th request returns 429
  - [ ] Rate limit is per-IP
  - [ ] Retry-After header is present

- [ ] **History Endpoint**
  - [ ] 60 requests/min limit is enforced
  - [ ] Rate limit is per-IP
  - [ ] Admin users have higher limits (optional)

- [ ] **Auth Endpoints**
  - [ ] Login has 5 attempts/min limit
  - [ ] Failed login attempts are rate limited
  - [ ] Rate limit violations are logged

### 2.4 Timestamp Security

- [ ] **Server-Controlled Timestamps**
  - [ ] Client cannot set timestamp in clock-in
  - [ ] Server time is always used
  - [ ] Client timezone is ignored

- [ ] **Manual Time Entry** (if implemented)
  - [ ] Only allowed within ±5min window
  - [ ] Backdating is prevented
  - [ ] All manual entries are logged in audit_log

- [ ] **Rounding Calculation**
  - [ ] Rounding is calculated server-side
  - [ ] Client cannot manipulate timestamp_gerundet
  - [ ] differenz_sekunden is calculated, not accepted from client

### 2.5 Audit Logging

- [ ] **All Critical Actions Are Logged**
  - [ ] Clock-in/out events
  - [ ] Time entry edits
  - [ ] Time entry deletions
  - [ ] Admin actions
  - [ ] Failed authentication attempts

- [ ] **Audit Log Fields**
  - [ ] tenant_id
  - [ ] user_id
  - [ ] aktion (action type)
  - [ ] entitaet_typ (entity type)
  - [ ] entitaet_id (entity ID)
  - [ ] alt_wert (old value)
  - [ ] neuer_wert (new value)
  - [ ] timestamp
  - [ ] ip_adresse

- [ ] **Audit Log Protection**
  - [ ] Audit logs cannot be edited
  - [ ] Audit logs cannot be deleted (except by admin)
  - [ ] Audit logs respect RLS (tenant isolation)

---

## 3. Infrastructure Security

### 3.1 Database Security

- [ ] **PostgreSQL Configuration**
  - [ ] RLS is enabled on all tenant tables
  - [ ] RLS policies are correct and tested
  - [ ] Service role key is not exposed to frontend
  - [ ] Anon key has minimal permissions
  - [ ] Database backups are encrypted

- [ ] **Supabase Security** (if using Supabase)
  - [ ] JWT secret is properly configured
  - [ ] Service role key is stored in environment variables
  - [ ] Anon key is used for frontend
  - [ ] Email confirmation is enabled
  - [ ] Password strength requirements are enforced

### 3.2 API Security

- [ ] **HTTPS Only**
  - [ ] Production uses HTTPS
  - [ ] HTTP redirects to HTTPS
  - [ ] HSTS header is set
  - [ ] SSL/TLS certificate is valid

- [ ] **Security Headers**
  - [ ] X-Content-Type-Options: nosniff
  - [ ] X-Frame-Options: DENY
  - [ ] X-XSS-Protection: 1; mode=block
  - [ ] Strict-Transport-Security: max-age=31536000
  - [ ] Content-Security-Policy is set
  - [ ] Referrer-Policy is set

- [ ] **CORS Configuration**
  - [ ] Only allowed origins are permitted
  - [ ] Credentials are properly handled
  - [ ] Wildcard (*) is NOT used in production

### 3.3 Secrets Management

- [ ] **Environment Variables**
  - [ ] JWT_SECRET is strong and unique
  - [ ] DATABASE_URL is not exposed
  - [ ] SUPABASE_SERVICE_ROLE_KEY is not in code
  - [ ] All secrets are in .env (not committed)
  - [ ] .env is in .gitignore

- [ ] **Production Secrets**
  - [ ] Secrets are rotated before production
  - [ ] Different secrets for dev/staging/prod
  - [ ] Secrets are stored in secure vault (e.g., AWS Secrets Manager)

---

## 4. Code Security Review

### 4.1 Code Quality

- [ ] **No Hardcoded Secrets**
  - [ ] No API keys in code
  - [ ] No passwords in code
  - [ ] No database credentials in code

- [ ] **Error Handling**
  - [ ] Errors don't expose sensitive information
  - [ ] Stack traces are not shown to users
  - [ ] Database errors are generic ("Internal server error")

- [ ] **Logging**
  - [ ] Passwords are not logged
  - [ ] Tokens are not logged
  - [ ] PII is not logged (or is redacted)
  - [ ] Logs are structured (JSON)

### 4.2 Dependency Security

Run dependency check:

```bash
pip-audit
# or
safety check
```

- [ ] **No Known Vulnerabilities**
  - [ ] All dependencies are up to date
  - [ ] No critical/high severity CVEs
  - [ ] Deprecated packages are replaced

---

## 5. Compliance Checks

### 5.1 GDPR Compliance

- [ ] **Data Minimization**
  - [ ] Only necessary GPS data is collected
  - [ ] GPS consent is explicit
  - [ ] GPS purpose (zweck) is specified
  - [ ] Data retention policy is documented

- [ ] **User Rights**
  - [ ] Users can access their data
  - [ ] Users can delete their data (GDPR right to erasure)
  - [ ] Data export is available (GDPR right to portability)

### 5.2 ArGV 1 Compliance (Swiss Labor Law)

- [ ] **Time Tracking Requirements**
  - [ ] All work time is recorded
  - [ ] Breaks are tracked
  - [ ] Overtime is calculated correctly
  - [ ] Time records cannot be backdated beyond erlaubte_edit_tage

- [ ] **Audit Trail**
  - [ ] All changes to time entries are logged
  - [ ] Audit logs are immutable
  - [ ] Audit logs are retained for required period

---

## 6. Performance & Availability

### 6.1 Rate Limiting

- [ ] **Appropriate Limits**
  - [ ] Clock-in: 10/min
  - [ ] History: 60/min
  - [ ] Login: 5/min
  - [ ] Limits are enforced per-IP

### 6.2 Monitoring

- [ ] **Security Metrics** (if implemented)
  - [ ] Failed auth attempts are tracked
  - [ ] Rate limit violations are tracked
  - [ ] Anomalous activity is detected
  - [ ] Metrics are exported to monitoring system

---

## 7. Documentation

- [ ] **Security Documentation**
  - [ ] Security architecture is documented
  - [ ] Threat model is documented
  - [ ] Security fixes (F1-F7) are documented
  - [ ] Penetration test guide exists

- [ ] **Runbooks**
  - [ ] Incident response plan
  - [ ] Security breach protocol
  - [ ] Secret rotation procedure

---

## 8. Sign-Off

### Automated Tests

- [ ] All pytest tests pass
- [ ] OWASP ZAP scan shows no critical/high findings
- [ ] SQLMap shows no SQL injection vulnerabilities

**Tested by:** _______________
**Date:** _______________
**Test Environment:** _______________

### Manual Tests

- [ ] All manual tests completed
- [ ] All findings documented
- [ ] All critical issues resolved

**Tested by:** _______________
**Date:** _______________

### Security Review

- [ ] Code reviewed for security issues
- [ ] Dependencies checked for vulnerabilities
- [ ] Infrastructure reviewed
- [ ] Compliance requirements verified

**Reviewed by:** _______________
**Date:** _______________

### Final Approval

- [ ] All tests passed
- [ ] All findings resolved or accepted
- [ ] Ready for production deployment

**Approved by:** _______________
**Date:** _______________
**Signature:** _______________

---

## Notes

Use this space to document any findings, exceptions, or additional notes:

```
[Add notes here]
```

---

**IMPORTANT:** This checklist must be completed before EVERY production deployment.

If any item fails:
1. Document the failure
2. Create a ticket to fix it
3. Do NOT deploy to production until fixed
4. Re-run this checklist after fix
