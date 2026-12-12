#!/bin/bash
#
# OWASP ZAP Security Scan Runner for TimeStamps Backend
#
# This script runs automated security scans using OWASP ZAP Docker container
#
# Usage:
#   ./security/run-zap-scan.sh [OPTIONS]
#
# Options:
#   --target URL      Target URL to scan (default: http://localhost:8000)
#   --type TYPE       Scan type: baseline|full|api (default: baseline)
#   --output DIR      Output directory for reports (default: ./security/reports)
#   --token TOKEN     JWT token for authenticated scanning
#   --ci              CI mode (fail on warnings)
#
# Examples:
#   # Basic baseline scan
#   ./security/run-zap-scan.sh
#
#   # Full scan with authentication
#   ./security/run-zap-scan.sh --type full --token "eyJhbG..."
#
#   # API scan for CI/CD
#   ./security/run-zap-scan.sh --type api --ci
#

set -e  # Exit on error

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Default configuration
TARGET_URL="${TARGET_URL:-http://host.docker.internal:8000}"
SCAN_TYPE="${SCAN_TYPE:-baseline}"
OUTPUT_DIR="${OUTPUT_DIR:-./security/reports}"
CI_MODE=false
JWT_TOKEN="${JWT_TOKEN:-}"

# Parse command line arguments
while [[ $# -gt 0 ]]; do
    case $1 in
        --target)
            TARGET_URL="$2"
            shift 2
            ;;
        --type)
            SCAN_TYPE="$2"
            shift 2
            ;;
        --output)
            OUTPUT_DIR="$2"
            shift 2
            ;;
        --token)
            JWT_TOKEN="$2"
            shift 2
            ;;
        --ci)
            CI_MODE=true
            shift
            ;;
        *)
            echo "Unknown option: $1"
            exit 1
            ;;
    esac
done

# Create output directory
mkdir -p "$OUTPUT_DIR"

# Print configuration
echo -e "${GREEN}=== OWASP ZAP Security Scan ===${NC}"
echo "Target URL: $TARGET_URL"
echo "Scan Type: $SCAN_TYPE"
echo "Output Dir: $OUTPUT_DIR"
echo "CI Mode: $CI_MODE"
echo ""

# Check if backend is running
echo -e "${YELLOW}Checking if backend is running...${NC}"
if curl -s -f "$TARGET_URL/health" > /dev/null 2>&1; then
    echo -e "${GREEN}✓ Backend is running${NC}"
else
    echo -e "${RED}✗ Backend is not accessible at $TARGET_URL${NC}"
    echo "Please start the backend first: uvicorn app.main:app --reload"
    exit 1
fi

# Pull latest ZAP Docker image
echo -e "${YELLOW}Pulling latest OWASP ZAP Docker image...${NC}"
docker pull owasp/zap2docker-stable

# Prepare ZAP options
ZAP_OPTIONS=""

# Add JWT token if provided
if [ -n "$JWT_TOKEN" ]; then
    echo -e "${YELLOW}Using JWT token for authenticated scanning${NC}"
    ZAP_OPTIONS="$ZAP_OPTIONS -z \"-config replacer.full_list(0).description='Auth Header' -config replacer.full_list(0).enabled=true -config replacer.full_list(0).matchtype=REQ_HEADER -config replacer.full_list(0).matchstr=Authorization -config replacer.full_list(0).replacement='Bearer $JWT_TOKEN'\""
fi

# Add CI mode options
if [ "$CI_MODE" = true ]; then
    echo -e "${YELLOW}Running in CI mode (will fail on medium+ findings)${NC}"
    ZAP_OPTIONS="$ZAP_OPTIONS -l WARN"
fi

# Run scan based on type
echo -e "${YELLOW}Starting $SCAN_TYPE scan...${NC}"

case $SCAN_TYPE in
    baseline)
        # Baseline scan: passive scan only, quick
        docker run --rm \
            -v "$(pwd)/$OUTPUT_DIR":/zap/wrk/:rw \
            -v "$(pwd)/security":/zap/config/:ro \
            -t owasp/zap2docker-stable \
            zap-baseline.py \
            -t "$TARGET_URL" \
            -c /zap/config/zap-config.yml \
            -r zap-baseline-report.html \
            -J zap-baseline-report.json \
            -w zap-baseline-report.md \
            $ZAP_OPTIONS
        ;;

    full)
        # Full scan: passive + active scan, slower but thorough
        echo -e "${YELLOW}⚠️  Full scan can take 30-60 minutes${NC}"
        docker run --rm \
            -v "$(pwd)/$OUTPUT_DIR":/zap/wrk/:rw \
            -v "$(pwd)/security":/zap/config/:ro \
            -t owasp/zap2docker-stable \
            zap-full-scan.py \
            -t "$TARGET_URL" \
            -c /zap/config/zap-config.yml \
            -r zap-full-report.html \
            -J zap-full-report.json \
            -w zap-full-report.md \
            $ZAP_OPTIONS
        ;;

    api)
        # API scan: OpenAPI/Swagger based scan
        echo -e "${YELLOW}Running API scan using OpenAPI spec${NC}"
        docker run --rm \
            -v "$(pwd)/$OUTPUT_DIR":/zap/wrk/:rw \
            -v "$(pwd)/security":/zap/config/:ro \
            -t owasp/zap2docker-stable \
            zap-api-scan.py \
            -t "$TARGET_URL/openapi.json" \
            -f openapi \
            -c /zap/config/zap-config.yml \
            -r zap-api-report.html \
            -J zap-api-report.json \
            -w zap-api-report.md \
            $ZAP_OPTIONS
        ;;

    *)
        echo -e "${RED}Unknown scan type: $SCAN_TYPE${NC}"
        echo "Valid types: baseline, full, api"
        exit 1
        ;;
esac

SCAN_EXIT_CODE=$?

# Display results
echo ""
echo -e "${GREEN}=== Scan Complete ===${NC}"
echo "Reports saved to: $OUTPUT_DIR"
echo ""

# List generated reports
echo "Generated reports:"
ls -lh "$OUTPUT_DIR"/*.{html,json,md} 2>/dev/null | awk '{print "  - " $9 " (" $5 ")"}'

echo ""

# Parse JSON report for summary
if [ -f "$OUTPUT_DIR/zap-${SCAN_TYPE}-report.json" ]; then
    echo -e "${YELLOW}Scan Summary:${NC}"

    # Extract alert counts (requires jq)
    if command -v jq &> /dev/null; then
        CRITICAL=$(jq '[.site[].alerts[] | select(.riskcode=="3")] | length' "$OUTPUT_DIR/zap-${SCAN_TYPE}-report.json")
        HIGH=$(jq '[.site[].alerts[] | select(.riskcode=="2")] | length' "$OUTPUT_DIR/zap-${SCAN_TYPE}-report.json")
        MEDIUM=$(jq '[.site[].alerts[] | select(.riskcode=="1")] | length' "$OUTPUT_DIR/zap-${SCAN_TYPE}-report.json")
        LOW=$(jq '[.site[].alerts[] | select(.riskcode=="0")] | length' "$OUTPUT_DIR/zap-${SCAN_TYPE}-report.json")

        echo "  Critical: $CRITICAL"
        echo "  High:     $HIGH"
        echo "  Medium:   $MEDIUM"
        echo "  Low:      $LOW"

        # Check if scan should fail
        if [ "$CI_MODE" = true ]; then
            if [ "$CRITICAL" -gt 0 ] || [ "$HIGH" -gt 0 ]; then
                echo ""
                echo -e "${RED}✗ Security scan FAILED: Critical or High findings detected${NC}"
                exit 1
            elif [ "$MEDIUM" -gt 0 ]; then
                echo ""
                echo -e "${YELLOW}⚠ Security scan WARNING: Medium findings detected${NC}"
                # Don't fail, just warn
            else
                echo ""
                echo -e "${GREEN}✓ Security scan PASSED: No critical/high findings${NC}"
            fi
        fi
    else
        echo -e "${YELLOW}Install 'jq' for detailed summary${NC}"
    fi
fi

# Open HTML report in browser (optional, only in non-CI mode)
if [ "$CI_MODE" = false ]; then
    HTML_REPORT="$OUTPUT_DIR/zap-${SCAN_TYPE}-report.html"
    if [ -f "$HTML_REPORT" ]; then
        echo ""
        read -p "Open HTML report in browser? (y/N) " -n 1 -r
        echo
        if [[ $REPLY =~ ^[Yy]$ ]]; then
            if command -v xdg-open &> /dev/null; then
                xdg-open "$HTML_REPORT"
            elif command -v open &> /dev/null; then
                open "$HTML_REPORT"
            else
                echo "Please open manually: $HTML_REPORT"
            fi
        fi
    fi
fi

# Exit with ZAP's exit code
exit $SCAN_EXIT_CODE
