#!/bin/bash
#
# SQLMap Security Testing for TimeStamps Backend
#
# This script runs automated SQL injection tests using SQLMap
#
# Usage:
#   ./security/sqlmap-test.sh [OPTIONS]
#
# Options:
#   --target URL      Target URL (default: http://localhost:8000)
#   --token TOKEN     JWT token for authenticated testing
#   --level LEVEL     Test level 1-5 (default: 3)
#   --risk RISK       Risk level 1-3 (default: 2)
#   --output DIR      Output directory (default: ./security/sqlmap-output)
#
# Examples:
#   # Basic test with authentication
#   ./security/sqlmap-test.sh --token "eyJhbG..."
#
#   # Aggressive test (higher risk)
#   ./security/sqlmap-test.sh --level 5 --risk 3 --token "eyJhbG..."
#

set -e  # Exit on error

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

# Default configuration
TARGET_URL="${TARGET_URL:-http://localhost:8000}"
JWT_TOKEN="${JWT_TOKEN:-}"
LEVEL="${LEVEL:-3}"
RISK="${RISK:-2}"
OUTPUT_DIR="${OUTPUT_DIR:-./security/sqlmap-output}"

# Parse arguments
while [[ $# -gt 0 ]]; do
    case $1 in
        --target)
            TARGET_URL="$2"
            shift 2
            ;;
        --token)
            JWT_TOKEN="$2"
            shift 2
            ;;
        --level)
            LEVEL="$2"
            shift 2
            ;;
        --risk)
            RISK="$2"
            shift 2
            ;;
        --output)
            OUTPUT_DIR="$2"
            shift 2
            ;;
        *)
            echo "Unknown option: $1"
            exit 1
            ;;
    esac
done

# Create output directory
mkdir -p "$OUTPUT_DIR"

# Check if JWT token is provided
if [ -z "$JWT_TOKEN" ]; then
    echo -e "${YELLOW}⚠️  No JWT token provided${NC}"
    echo "SQL injection testing will be limited to public endpoints"
    echo "Provide a token with: --token \"your_jwt_token\""
    echo ""
fi

# Print configuration
echo -e "${GREEN}=== SQLMap SQL Injection Testing ===${NC}"
echo "Target: $TARGET_URL"
echo "Level: $LEVEL (1=basic, 5=thorough)"
echo "Risk: $RISK (1=safe, 3=heavy)"
echo "Output: $OUTPUT_DIR"
echo ""

# Check if backend is running
echo -e "${YELLOW}Checking if backend is running...${NC}"
if curl -s -f "$TARGET_URL/health" > /dev/null 2>&1; then
    echo -e "${GREEN}✓ Backend is running${NC}"
else
    echo -e "${RED}✗ Backend is not accessible${NC}"
    exit 1
fi

# Check if sqlmap is installed
if ! command -v sqlmap &> /dev/null; then
    echo -e "${RED}✗ sqlmap is not installed${NC}"
    echo ""
    echo "Install sqlmap:"
    echo "  # Using pip:"
    echo "  pip install sqlmap"
    echo ""
    echo "  # Using apt:"
    echo "  sudo apt install sqlmap"
    echo ""
    echo "  # Using docker:"
    echo "  docker pull paoloo/sqlmap"
    exit 1
fi

echo -e "${GREEN}✓ sqlmap is installed${NC}"
echo ""

# Common sqlmap options
SQLMAP_OPTS="--batch --level=$LEVEL --risk=$RISK --output-dir=$OUTPUT_DIR --flush-session"

# Add JWT token if provided
if [ -n "$JWT_TOKEN" ]; then
    SQLMAP_OPTS="$SQLMAP_OPTS --headers='Authorization: Bearer $JWT_TOKEN'"
fi

# Counter for tests
TOTAL_TESTS=0
VULNERABLE=0

# Function to run sqlmap test
run_sqlmap_test() {
    local endpoint=$1
    local method=${2:-GET}
    local data=${3:-}
    local description=$4

    TOTAL_TESTS=$((TOTAL_TESTS + 1))

    echo -e "${YELLOW}[Test $TOTAL_TESTS] $description${NC}"
    echo "Endpoint: $endpoint"
    echo "Method: $method"

    local cmd="sqlmap -u \"$TARGET_URL$endpoint\" $SQLMAP_OPTS"

    if [ "$method" = "POST" ]; then
        cmd="$cmd --method=POST --data='$data' --headers='Content-Type: application/json'"
    fi

    echo "Running: $cmd"
    echo ""

    # Run sqlmap and capture exit code
    set +e  # Don't exit on error
    eval $cmd
    local exit_code=$?
    set -e

    if [ $exit_code -eq 0 ]; then
        echo -e "${GREEN}✓ No SQL injection vulnerability found${NC}"
    else
        echo -e "${RED}✗ Potential SQL injection vulnerability detected!${NC}"
        VULNERABLE=$((VULNERABLE + 1))
    fi

    echo ""
    echo "---"
    echo ""
}

# =============================================================================
# TEST: Clock-In Endpoint
# =============================================================================

echo -e "${GREEN}=== Testing Clock-In Endpoint ===${NC}"
echo ""

run_sqlmap_test \
    "/api/v1/zeiterfassung/clockin" \
    "POST" \
    '{"typ":"start","notiz":"test"}' \
    "SQL injection in notiz field"

run_sqlmap_test \
    "/api/v1/zeiterfassung/clockin" \
    "POST" \
    '{"typ":"start","notiz":"test","auftrag_id":"11111111-1111-1111-1111-111111111111"}' \
    "SQL injection in auftrag_id field"

# =============================================================================
# TEST: History Endpoint (Query Parameters)
# =============================================================================

echo -e "${GREEN}=== Testing History Endpoint ===${NC}"
echo ""

run_sqlmap_test \
    "/api/v1/zeiterfassung/history?limit=10" \
    "GET" \
    "" \
    "SQL injection in limit parameter"

run_sqlmap_test \
    "/api/v1/zeiterfassung/history?offset=0" \
    "GET" \
    "" \
    "SQL injection in offset parameter"

run_sqlmap_test \
    "/api/v1/zeiterfassung/history?typ=start" \
    "GET" \
    "" \
    "SQL injection in typ parameter"

# =============================================================================
# TEST: Update Endpoint (Path Parameters)
# =============================================================================

echo -e "${GREEN}=== Testing Update Endpoint ===${NC}"
echo ""

run_sqlmap_test \
    "/api/v1/zeiterfassung/entries/11111111-1111-1111-1111-111111111111" \
    "PATCH" \
    '{"notiz":"updated"}' \
    "SQL injection in entry_id path parameter"

run_sqlmap_test \
    "/api/v1/zeiterfassung/entries/11111111-1111-1111-1111-111111111111" \
    "PATCH" \
    '{"notiz":"test with ' OR 1=1--"}' \
    "SQL injection in notiz field (update)"

# =============================================================================
# TEST: Delete Endpoint
# =============================================================================

echo -e "${GREEN}=== Testing Delete Endpoint ===${NC}"
echo ""

run_sqlmap_test \
    "/api/v1/zeiterfassung/entries/11111111-1111-1111-1111-111111111111" \
    "DELETE" \
    "" \
    "SQL injection in entry_id (delete)"

# =============================================================================
# SUMMARY
# =============================================================================

echo ""
echo -e "${GREEN}=== SQLMap Testing Complete ===${NC}"
echo ""
echo "Total Tests: $TOTAL_TESTS"
echo "Vulnerable: $VULNERABLE"
echo ""

if [ $VULNERABLE -eq 0 ]; then
    echo -e "${GREEN}✓ No SQL injection vulnerabilities detected${NC}"
    echo ""
    echo "This is expected because:"
    echo "  1. SQLAlchemy ORM uses parameterized queries"
    echo "  2. Pydantic validates all inputs"
    echo "  3. PostgreSQL prepared statements prevent injection"
    exit 0
else
    echo -e "${RED}✗ SQL injection vulnerabilities found!${NC}"
    echo ""
    echo "CRITICAL: Fix immediately!"
    echo "Check reports in: $OUTPUT_DIR"
    exit 1
fi

# =============================================================================
# ADDITIONAL NOTES
# =============================================================================

# This script tests for SQL injection vulnerabilities.
# Expected result: NO vulnerabilities
#
# Why we expect no vulnerabilities:
# 1. SQLAlchemy ORM automatically uses parameterized queries
# 2. Pydantic validates all input types
# 3. PostgreSQL prepared statements prevent SQL injection
# 4. RLS policies add an extra layer of protection
#
# If vulnerabilities are found:
# 1. Check if raw SQL is being used anywhere
# 2. Verify Pydantic models validate all inputs
# 3. Check for string concatenation in queries
# 4. Review ORM query construction
#
# False positives:
# SQLMap may report false positives if:
# - Rate limiting blocks requests (429 errors)
# - Authentication fails (401/403 errors)
# - Input validation rejects payloads (422 errors)
#
# These are actually GOOD - they mean the security controls are working!
