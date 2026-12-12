#!/bin/bash
#
# Master Security Test Runner
# Runs all security tests for TimeStamps Backend
#
# Usage: ./security/run-all-security-tests.sh
#

set -e

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

# Configuration
BACKEND_DIR="./zeitralle/backend"
REPORTS_DIR="./security/reports"
TIMESTAMP=$(date +%Y%m%d_%H%M%S)

# Create reports directory
mkdir -p "$REPORTS_DIR"

# Track test results
TOTAL_TESTS=0
PASSED_TESTS=0
FAILED_TESTS=0

# Function to print section header
print_header() {
    echo ""
    echo -e "${BLUE}================================================${NC}"
    echo -e "${BLUE}  $1${NC}"
    echo -e "${BLUE}================================================${NC}"
    echo ""
}

# Function to run test and track result
run_test() {
    local test_name=$1
    local test_command=$2

    TOTAL_TESTS=$((TOTAL_TESTS + 1))

    echo -e "${YELLOW}Running: $test_name${NC}"
    echo "Command: $test_command"
    echo ""

    if eval $test_command; then
        echo -e "${GREEN}✓ $test_name PASSED${NC}"
        PASSED_TESTS=$((PASSED_TESTS + 1))
        return 0
    else
        echo -e "${RED}✗ $test_name FAILED${NC}"
        FAILED_TESTS=$((FAILED_TESTS + 1))
        return 1
    fi
}

# =============================================================================
# START TESTS
# =============================================================================

print_header "TimeStamps Security Test Suite - $TIMESTAMP"

echo "This will run:"
echo "  1. Pytest security tests"
echo "  2. OWASP ZAP baseline scan"
echo "  3. Dependency security scan"
echo "  4. Code quality checks"
echo ""

read -p "Continue? (y/N) " -n 1 -r
echo
if [[ ! $REPLY =~ ^[Yy]$ ]]; then
    echo "Aborted."
    exit 1
fi

# =============================================================================
# 1. PYTEST SECURITY TESTS
# =============================================================================

print_header "1. Pytest Security Tests"

# Check if backend directory exists
if [ ! -d "$BACKEND_DIR" ]; then
    echo -e "${RED}Error: Backend directory not found: $BACKEND_DIR${NC}"
    exit 1
fi

# Install dependencies
echo -e "${YELLOW}Installing dependencies...${NC}"
cd "$BACKEND_DIR"
pip install -q -r requirements.txt
pip install -q pytest pytest-cov pytest-asyncio

# Set environment variables
export JWT_SECRET="test_secret_key_for_security_testing"
export JWT_ALGORITHM="HS256"

# Run pytest tests
run_test "Pytest Security Tests" \
    "pytest tests/security/ -v --tb=short --cov=app --cov-report=html --cov-report=term-missing 2>&1 | tee $REPORTS_DIR/pytest-output-$TIMESTAMP.txt" \
    || true

# Copy coverage report
if [ -f "htmlcov/index.html" ]; then
    cp -r htmlcov "$REPORTS_DIR/coverage-$TIMESTAMP/"
    echo "Coverage report: $REPORTS_DIR/coverage-$TIMESTAMP/index.html"
fi

cd - > /dev/null

# =============================================================================
# 2. DEPENDENCY SECURITY SCAN
# =============================================================================

print_header "2. Dependency Security Scan"

# Install scanning tools
pip install -q pip-audit safety

cd "$BACKEND_DIR"

# Run pip-audit
run_test "pip-audit" \
    "pip-audit -r requirements.txt --desc 2>&1 | tee $REPORTS_DIR/pip-audit-$TIMESTAMP.txt" \
    || true

# Run safety
run_test "Safety Check" \
    "safety check --json 2>&1 | tee $REPORTS_DIR/safety-$TIMESTAMP.json" \
    || true

cd - > /dev/null

# =============================================================================
# 3. CODE QUALITY & SECURITY LINTING
# =============================================================================

print_header "3. Code Quality & Security Linting"

# Install linters
pip install -q bandit ruff

cd "$BACKEND_DIR"

# Run Bandit (security linter)
run_test "Bandit Security Linter" \
    "bandit -r app/ -ll 2>&1 | tee $REPORTS_DIR/bandit-$TIMESTAMP.txt" \
    || true

# Run Ruff (fast linter)
run_test "Ruff Linter" \
    "ruff check app/ 2>&1 | tee $REPORTS_DIR/ruff-$TIMESTAMP.txt" \
    || true

cd - > /dev/null

# =============================================================================
# 4. OWASP ZAP SCAN (Optional - requires running backend)
# =============================================================================

print_header "4. OWASP ZAP Security Scan"

echo -e "${YELLOW}Checking if backend is running...${NC}"
if curl -s -f http://localhost:8000/health > /dev/null 2>&1; then
    echo -e "${GREEN}✓ Backend is running${NC}"

    echo ""
    read -p "Run OWASP ZAP scan? This may take 5-10 minutes. (y/N) " -n 1 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        run_test "OWASP ZAP Baseline Scan" \
            "./security/run-zap-scan.sh --type baseline --output $REPORTS_DIR" \
            || true
    else
        echo -e "${YELLOW}Skipping ZAP scan${NC}"
    fi
else
    echo -e "${YELLOW}Backend is not running. Skipping ZAP scan.${NC}"
    echo "To run ZAP scan:"
    echo "  1. Start backend: cd zeitralle/backend && uvicorn app.main:app"
    echo "  2. Run: ./security/run-zap-scan.sh"
fi

# =============================================================================
# 5. SQLMAP TESTS (Optional - requires running backend and JWT token)
# =============================================================================

print_header "5. SQLMap Security Tests"

if curl -s -f http://localhost:8000/health > /dev/null 2>&1; then
    echo -e "${YELLOW}SQLMap tests require a valid JWT token.${NC}"
    echo ""
    read -p "Do you have a JWT token? (y/N) " -n 1 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        read -p "Enter JWT token: " jwt_token
        run_test "SQLMap Tests" \
            "./security/sqlmap-test.sh --token \"$jwt_token\" --output $REPORTS_DIR" \
            || true
    else
        echo -e "${YELLOW}Skipping SQLMap tests${NC}"
    fi
else
    echo -e "${YELLOW}Backend is not running. Skipping SQLMap tests.${NC}"
fi

# =============================================================================
# SUMMARY
# =============================================================================

print_header "Security Test Summary"

echo "Total Tests: $TOTAL_TESTS"
echo -e "${GREEN}Passed: $PASSED_TESTS${NC}"
echo -e "${RED}Failed: $FAILED_TESTS${NC}"
echo ""

# Generate summary file
SUMMARY_FILE="$REPORTS_DIR/summary-$TIMESTAMP.txt"
cat > "$SUMMARY_FILE" << EOF
TimeStamps Security Test Summary
================================
Date: $TIMESTAMP

Test Results:
-------------
Total Tests: $TOTAL_TESTS
Passed: $PASSED_TESTS
Failed: $FAILED_TESTS

Reports Generated:
------------------
EOF

ls -lh "$REPORTS_DIR"/*-$TIMESTAMP* >> "$SUMMARY_FILE" 2>/dev/null || true

echo "Summary saved to: $SUMMARY_FILE"
echo ""

# List all reports
echo "Reports generated in: $REPORTS_DIR"
ls -lh "$REPORTS_DIR"/*-$TIMESTAMP* 2>/dev/null | awk '{print "  - " $9}' || true
echo ""

# Overall result
if [ $FAILED_TESTS -eq 0 ]; then
    echo -e "${GREEN}=====================================${NC}"
    echo -e "${GREEN}  ✓ ALL SECURITY TESTS PASSED${NC}"
    echo -e "${GREEN}=====================================${NC}"
    exit 0
else
    echo -e "${RED}=====================================${NC}"
    echo -e "${RED}  ✗ SOME SECURITY TESTS FAILED${NC}"
    echo -e "${RED}=====================================${NC}"
    echo ""
    echo "Review the reports in: $REPORTS_DIR"
    echo ""
    echo -e "${YELLOW}Do NOT deploy to production until all tests pass!${NC}"
    exit 1
fi
