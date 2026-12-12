# TimeStamps Backend - Test Suite

## Overview

Comprehensive testing infrastructure for the TimeStamps multi-tenant time tracking system.

**Test Coverage Goal**: >80%

## Test Structure

```
tests/
├── conftest.py                 # Global fixtures and configuration
├── pytest.ini                  # Pytest configuration
├── unit/                       # Unit tests (60% of test pyramid)
│   ├── test_rundung.py        # ⭐ CRITICAL: Rounding logic (50+ tests)
│   ├── test_middleware.py     # Middleware tests
│   └── test_config.py         # Configuration tests
├── integration/                # Integration tests (30% of test pyramid)
│   ├── test_auth.py           # Authentication endpoints
│   ├── test_zeiterfassung.py # Time tracking endpoints
│   ├── test_kolonnen.py       # Team management endpoints
│   ├── test_auftraege.py      # Project management endpoints
│   ├── test_performance.py    # Performance benchmarks
│   └── test_dsgvo.py          # GDPR compliance tests
├── e2e/                       # End-to-end tests (10% of test pyramid)
│   └── (future E2E tests)
└── fixtures/                  # Test data factories
    ├── __init__.py
    └── factories.py           # Factory Boy factories

```

## Running Tests

### Run All Tests

```bash
cd <APP_DIR>/zeitralle/backend
pytest
```

### Run Specific Test Categories

```bash
# Unit tests only
pytest tests/unit -v

# Integration tests only
pytest tests/integration -v

# Critical tests only (must pass before deployment!)
pytest -m critical -v

# Rounding logic tests (CRITICAL)
pytest tests/unit/test_rundung.py -v

# Performance tests
pytest -m performance -v

# DSGVO compliance tests
pytest -m dsgvo -v

# Multi-tenant isolation tests
pytest -m multi_tenant -v
```

### Run with Coverage

```bash
# Generate coverage report
pytest --cov=app --cov-report=html --cov-report=term-missing

# Open coverage report
open htmlcov/index.html
```

### Run Specific Tests

```bash
# Run single test file
pytest tests/unit/test_rundung.py -v

# Run single test class
pytest tests/unit/test_rundung.py::TestRundungsService -v

# Run single test
pytest tests/unit/test_rundung.py::TestRundungsService::test_15min_clock_in_morgens -v
```

### Run Fast Tests Only (exclude slow tests)

```bash
pytest -m "not slow" -v
```

## Test Markers

Tests are categorized with pytest markers:

- `@pytest.mark.unit` - Unit tests
- `@pytest.mark.integration` - Integration tests
- `@pytest.mark.e2e` - End-to-end tests
- `@pytest.mark.critical` - Must pass before deployment
- `@pytest.mark.rundung` - Rounding logic tests
- `@pytest.mark.dsgvo` - GDPR compliance tests
- `@pytest.mark.security` - Security-related tests
- `@pytest.mark.performance` - Performance benchmarks
- `@pytest.mark.multi_tenant` - Multi-tenant isolation tests
- `@pytest.mark.slow` - Tests that take >1 second

## Test Statistics

### Unit Tests

| Module | Tests | Status | Coverage |
|--------|-------|--------|----------|
| test_rundung.py | 50+ | ⏳ Ready | 100% (target) |
| test_middleware.py | 25+ | ⏳ Ready | 95% (target) |
| test_config.py | 8 | ⏳ Ready | 90% (target) |

### Integration Tests

| Module | Tests | Status | Coverage |
|--------|-------|--------|----------|
| test_auth.py | 20+ | ⏳ Stubs | - |
| test_zeiterfassung.py | 35+ | ⏳ Stubs | - |
| test_kolonnen.py | 15+ | ⏳ Stubs | - |
| test_auftraege.py | 12+ | ⏳ Stubs | - |
| test_performance.py | 20+ | ⏳ Stubs | - |
| test_dsgvo.py | 25+ | ⏳ Stubs | - |

**Total Tests**: 210+ tests ready to be activated as soon as API endpoints are implemented

## Critical Test Cases

### 🚨 MUST PASS Before Deployment

1. **Rounding Logic Tests** (`test_rundung.py`)
   - 15-minute rounding for clock-in/out
   - Edge cases (midnight, end of day)
   - Manipulation prevention
   - Idempotence checks

2. **Multi-Tenant Isolation** (`@pytest.mark.multi_tenant`)
   - Users cannot access other tenant data
   - Kolonnen/Aufträge are tenant-isolated
   - Admin privileges limited to own tenant

3. **DSGVO Compliance** (`test_dsgvo.py`)
   - Data export functionality
   - Deletion/pseudonymization
   - Consent management
   - Retention period handling

4. **Security** (`@pytest.mark.security`)
   - Password hashing
   - JWT validation
   - SQL injection prevention
   - XSS protection

## Test Data Generation

### Using Factories

```python
from tests.fixtures.factories import (
    UserFactory,
    KolonneFactory,
    ZeiterfassungFactory,
    FactoryBuilder
)

# Create single user
user = UserFactory()

# Create full tenant scenario
scenario = FactoryBuilder.create_full_tenant_scenario()
# Returns: tenant, admin, 3 kolonnenleiter, 15 mitarbeiter, 5 kolonnen, 10 aufträge

# Create realistic workday
workday = FactoryBuilder.create_workday_scenario(user_id="user-001")
# Returns: zeiterfassung with pausen
```

## Coverage Reports

### Generate HTML Coverage Report

```bash
pytest --cov=app --cov-report=html
open htmlcov/index.html
```

### Generate XML Coverage Report (for CI/CD)

```bash
pytest --cov=app --cov-report=xml
```

### Coverage Thresholds

- **Overall**: >80% required
- **Critical modules** (rundung.py): 100% required
- **Security modules**: >95% required
- **API endpoints**: >85% required

## Performance Benchmarks

### Running Benchmarks

```bash
# Run all performance tests
pytest -m performance -v

# Run with benchmark plugin (if installed)
pytest tests/integration/test_performance.py --benchmark-only
```

### Performance Targets

| Operation | Target | Critical |
|-----------|--------|----------|
| Health check | <50ms | ✅ |
| Login | <500ms | ✅ |
| Clock-In | <200ms | ✅ |
| List Zeiterfassung (100) | <500ms | ✅ |
| CSV Export (1 month) | <2s | ⚠️ |
| Single rounding | <1ms | ✅ |
| 1000 roundings | <100ms | ✅ |

## Continuous Integration

### GitHub Actions

Tests run automatically on:
- Push to `main` or `develop`
- Pull request creation
- Manual trigger

### CI Test Command

```bash
# Run all tests with coverage
pytest --cov=app --cov-report=xml --cov-report=term -v

# Fail if coverage < 80%
pytest --cov=app --cov-fail-under=80
```

## Debugging Tests

### Run with Verbose Output

```bash
pytest -vv
```

### Show Print Statements

```bash
pytest -s
```

### Stop on First Failure

```bash
pytest -x
```

### Run Last Failed Tests

```bash
pytest --lf
```

### Debug with PDB

```bash
pytest --pdb
```

## Common Issues

### Issue: Import Errors

**Solution**: Ensure you're in the backend directory and PYTHONPATH is set

```bash
cd <APP_DIR>/zeitralle/backend
export PYTHONPATH=<APP_DIR>/zeitralle/backend:$PYTHONPATH
pytest
```

### Issue: Database Connection Errors

**Solution**: Tests use in-memory SQLite by default, no database setup needed

### Issue: Async Test Warnings

**Solution**: Ensure pytest-asyncio is installed

```bash
pip install pytest-asyncio
```

## Next Steps

1. **Implement API endpoints** - Integration tests are ready as stubs
2. **Run unit tests** - Rounding logic tests can run now
3. **Add E2E tests** - Cypress/Playwright tests for user journeys
4. **Set up CI/CD** - Automated testing on every commit
5. **Monitor coverage** - Keep coverage >80%

## Resources

- [Pytest Documentation](https://docs.pytest.org/)
- [Factory Boy Documentation](https://factoryboy.readthedocs.io/)
- [pytest-asyncio Documentation](https://pytest-asyncio.readthedocs.io/)
- [Coverage.py Documentation](https://coverage.readthedocs.io/)

## Support

For questions or issues with tests, contact the QA team or create an issue in the GitHub repository.

---

**Last Updated**: 2025-01-18
**Test Infrastructure Version**: 1.0
**Status**: ✅ Ready for Development
