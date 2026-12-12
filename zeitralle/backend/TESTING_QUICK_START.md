# TimeStamps - Testing Quick Start Guide

## Integrationstests brauchen eine Postgres-DB

Die Integrationstests sprechen eine echte PostgreSQL-DB an (JSONB, INET,
UUID, generierte Spalten, Trigger). Die DB wird von
`scripts/bootstrap_test_db.py` gebaut - einmalig, reproduzierbar, ohne
Handarbeit:

```bash
cd zeitralle/backend

# DB bauen (idempotent, vorhandene Schritte werden uebersprungen)
python scripts/bootstrap_test_db.py

# Integrationstests laufen lassen
pytest tests/integration/ -o addopts=""
```

Ohne erreichbare DB ueberspringt die Suite ehrlich mit einem Grund im
Report - kein False-Green. Ein vorhandenes, aber unvollstaendiges Schema
wird neu gebaut (die alten Test-DBs hatten genau diesen Zustand).

Der Aufruf ohne Argumente nutzt `postgresql://test:test@localhost:5432/zeitralle_test`.
Andere Ziele ueber `--url` oder `TEST_DATABASE_URL`:

```bash
python scripts/bootstrap_test_db.py --url postgresql://user:pw@host:5432/db
python scripts/bootstrap_test_db.py --reset   # Datenbank komplett neu bauen
```

Der Default-Run (`pytest`) ignoriert `tests/integration/` weiterhin - die
Unit-Tests brauchen keine DB.


## 🚀 Get Started in 5 Minutes

### 1. Install Dependencies

```bash
cd <APP_DIR>/zeitralle/backend
pip install -r requirements.txt
```

### 2. Run Your First Tests

```bash
# Run all tests
pytest

# Run critical rounding tests (works without API!)
pytest tests/unit/test_rundung.py -v

# Run with coverage
pytest --cov=app --cov-report=html
```

### 3. Use the Test Runner

```bash
# Make executable
chmod +x run_tests.sh

# Run tests
./run_tests.sh critical     # Critical tests only
./run_tests.sh coverage     # Generate coverage report
./run_tests.sh help         # Show all commands
```

## 📊 Test Categories

### Critical Tests (Must Pass Before Deployment)
```bash
./run_tests.sh critical
```

**Includes**:
- ✅ Rounding logic (50+ tests)
- ✅ Multi-tenant isolation
- ✅ GDPR compliance
- ✅ Security validation

### Unit Tests (Fast, No Database)
```bash
./run_tests.sh unit
```

**Tests**:
- Rounding logic
- Middleware
- Configuration
- Business logic

### Integration Tests (Require API)
```bash
./run_tests.sh integration
```

**Tests**:
- Authentication
- Time tracking
- Team management
- Project management
- GDPR compliance

### Performance Tests
```bash
./run_tests.sh performance
```

**Benchmarks**:
- API response times
- Database queries
- Rounding calculations
- Concurrent load

## 🎯 Common Commands

```bash
# Fast feedback (skip slow tests)
./run_tests.sh fast

# Re-run only failed tests
./run_tests.sh failed

# Pre-deployment checks
./run_tests.sh check

# Specific test file
pytest tests/unit/test_rundung.py -v

# Single test
pytest tests/unit/test_rundung.py::TestRundungsService::test_15min_clock_in_morgens -v

# With debug output
pytest -vv -s
```

## 📈 Coverage Reports

```bash
# Generate HTML coverage report
pytest --cov=app --cov-report=html

# Open in browser
open htmlcov/index.html   # macOS
xdg-open htmlcov/index.html   # Linux
```

## 🔍 Test Markers

Filter tests by category:

```bash
pytest -m critical          # Critical tests
pytest -m rundung          # Rounding tests
pytest -m dsgvo            # GDPR tests
pytest -m performance      # Performance tests
pytest -m security         # Security tests
pytest -m multi_tenant     # Multi-tenant tests
pytest -m "not slow"       # Exclude slow tests
```

## 📁 Test Structure

```
tests/
├── unit/
│   ├── test_rundung.py       ⭐ 50+ critical tests
│   ├── test_middleware.py    25 tests
│   └── test_config.py        8 tests
│
├── integration/
│   ├── test_auth.py          20 tests
│   ├── test_zeiterfassung.py 40 tests
│   ├── test_kolonnen.py      15 tests
│   ├── test_auftraege.py     12 tests
│   ├── test_performance.py   20 tests
│   └── test_dsgvo.py         20 tests
│
└── fixtures/
    └── factories.py          Test data factories
```

## 🛠️ Development Workflow

### Before Each Commit
```bash
# Run fast tests
./run_tests.sh fast

# Check coverage
pytest --cov=app --cov-fail-under=80
```

### Before Creating PR
```bash
# Full test suite
./run_tests.sh all

# Pre-deployment checks
./run_tests.sh check
```

### Before Deployment
```bash
# Critical tests MUST pass
./run_tests.sh critical

# Verify coverage
./run_tests.sh coverage
```

## 📚 Documentation

- **Full Guide**: `tests/README.md`
- **Test Report**: `tests/TEST_REPORT.md`
- **This Guide**: `TESTING_QUICK_START.md`

## 🆘 Troubleshooting

### Import Errors
```bash
export PYTHONPATH=<APP_DIR>/zeitralle/backend:$PYTHONPATH
pytest
```

### Module Not Found
```bash
pip install -r requirements.txt
```

### Tests Not Found
```bash
cd <APP_DIR>/zeitralle/backend
pytest --collect-only
```

## 🎓 Learning Resources

- [Pytest Docs](https://docs.pytest.org/)
- [Factory Boy Docs](https://factoryboy.readthedocs.io/)
- [Coverage Docs](https://coverage.readthedocs.io/)

---

**Questions?** Check `tests/README.md` for detailed documentation.
