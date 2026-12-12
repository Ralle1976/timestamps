#!/bin/bash
# TimeStamps Backend - Test Runner Script
# Quick access to common test commands

set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Change to backend directory
cd "$(dirname "$0")"

echo -e "${BLUE}╔════════════════════════════════════════╗${NC}"
echo -e "${BLUE}║   TimeStamps Backend - Test Runner    ║${NC}"
echo -e "${BLUE}╚════════════════════════════════════════╝${NC}"
echo ""

# Function to print section headers
print_header() {
    echo -e "${YELLOW}▶ $1${NC}"
}

# Check if pytest is installed
if ! command -v pytest &> /dev/null; then
    echo -e "${RED}Error: pytest not found. Please install dependencies:${NC}"
    echo "  pip install -r requirements.txt"
    exit 1
fi

# Parse command line arguments
case "${1:-all}" in
    all)
        print_header "Running all tests..."
        pytest -v
        ;;

    unit)
        print_header "Running unit tests..."
        pytest tests/unit -v
        ;;

    integration)
        print_header "Running integration tests..."
        pytest tests/integration -v
        ;;

    critical)
        print_header "Running CRITICAL tests (must pass before deployment)..."
        pytest -m critical -v
        ;;

    rundung)
        print_header "Running rounding logic tests..."
        pytest tests/unit/test_rundung.py -v
        ;;

    middleware)
        print_header "Running middleware tests..."
        pytest tests/unit/test_middleware.py -v
        ;;

    auth)
        print_header "Running authentication tests..."
        pytest tests/integration/test_auth.py -v
        ;;

    zeiterfassung)
        print_header "Running zeiterfassung tests..."
        pytest tests/integration/test_zeiterfassung.py -v
        ;;

    performance)
        print_header "Running performance tests..."
        pytest -m performance -v
        ;;

    dsgvo)
        print_header "Running DSGVO compliance tests..."
        pytest -m dsgvo -v
        ;;

    coverage)
        print_header "Running tests with coverage report..."
        pytest --cov=app --cov-report=html --cov-report=term-missing
        echo ""
        echo -e "${GREEN}✓ Coverage report generated in htmlcov/index.html${NC}"
        ;;

    fast)
        print_header "Running fast tests only (excluding slow tests)..."
        pytest -m "not slow" -v
        ;;

    failed)
        print_header "Re-running last failed tests..."
        pytest --lf -v
        ;;

    watch)
        print_header "Running tests in watch mode..."
        echo -e "${YELLOW}Note: Install pytest-watch first: pip install pytest-watch${NC}"
        ptw -- -v
        ;;

    check)
        print_header "Running pre-deployment checks..."
        echo -e "${YELLOW}1. Running critical tests...${NC}"
        pytest -m critical -v || { echo -e "${RED}✗ Critical tests failed!${NC}"; exit 1; }

        echo ""
        echo -e "${YELLOW}2. Checking test coverage (must be >80%)...${NC}"
        pytest --cov=app --cov-fail-under=80 -q || { echo -e "${RED}✗ Coverage below 80%!${NC}"; exit 1; }

        echo ""
        echo -e "${YELLOW}3. Running rounding logic tests...${NC}"
        pytest tests/unit/test_rundung.py -v || { echo -e "${RED}✗ Rounding tests failed!${NC}"; exit 1; }

        echo ""
        echo -e "${GREEN}✓ All pre-deployment checks passed!${NC}"
        ;;

    help|--help|-h)
        echo "Usage: ./run_tests.sh [command]"
        echo ""
        echo "Commands:"
        echo "  all           - Run all tests (default)"
        echo "  unit          - Run unit tests only"
        echo "  integration   - Run integration tests only"
        echo "  critical      - Run critical tests (must pass before deployment)"
        echo "  rundung       - Run rounding logic tests"
        echo "  middleware    - Run middleware tests"
        echo "  auth          - Run authentication tests"
        echo "  zeiterfassung - Run zeiterfassung tests"
        echo "  performance   - Run performance tests"
        echo "  dsgvo         - Run DSGVO compliance tests"
        echo "  coverage      - Run tests with coverage report"
        echo "  fast          - Run fast tests only (exclude slow)"
        echo "  failed        - Re-run last failed tests"
        echo "  watch         - Run tests in watch mode (requires pytest-watch)"
        echo "  check         - Run pre-deployment checks"
        echo "  help          - Show this help message"
        echo ""
        echo "Examples:"
        echo "  ./run_tests.sh                 # Run all tests"
        echo "  ./run_tests.sh critical        # Run critical tests"
        echo "  ./run_tests.sh coverage        # Generate coverage report"
        echo "  ./run_tests.sh check           # Pre-deployment checks"
        ;;

    *)
        echo -e "${RED}Error: Unknown command '$1'${NC}"
        echo "Run './run_tests.sh help' for usage information"
        exit 1
        ;;
esac

exit 0
