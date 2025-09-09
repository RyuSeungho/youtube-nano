#!/bin/bash

echo "🧪 Running Shorts Video MCP Server test suite..."

# Activate virtual environment if it exists
if [ -d "venv" ]; then
    echo "🔄 Activating virtual environment..."
    source venv/bin/activate
fi

# Set Python path
export PYTHONPATH="${PYTHONPATH}:$(pwd)"

# Run different types of tests
echo ""
echo "🔹 Running unit tests..."
python -m pytest tests/unit/ -v \
    --cov=src \
    --cov-report=html:htmlcov \
    --cov-report=term-missing \
    --cov-report=xml \
    -m "not slow and not api"

if [ $? -ne 0 ]; then
    echo "❌ Unit tests failed!"
    exit 1
fi

echo ""
echo "🔹 Running integration tests..."
python -m pytest tests/integration/ -v -m "not slow and not api"

if [ $? -ne 0 ]; then
    echo "❌ Integration tests failed!"
    exit 1
fi

# Code quality checks
echo ""
echo "🔍 Running code quality checks..."

echo "  - Black (code formatting)..."
black src/ tests/ --check --diff

if [ $? -ne 0 ]; then
    echo "❌ Code formatting issues found! Run: black src/ tests/"
    exit 1
fi

echo "  - isort (import sorting)..."
isort src/ tests/ --check-only --diff

if [ $? -ne 0 ]; then
    echo "❌ Import sorting issues found! Run: isort src/ tests/"
    exit 1
fi

echo "  - flake8 (linting)..."
flake8 src/ tests/ --max-line-length=100 --ignore=E203,W503

if [ $? -ne 0 ]; then
    echo "❌ Linting issues found!"
    exit 1
fi

echo "  - mypy (type checking)..."
mypy src/ --ignore-missing-imports

if [ $? -ne 0 ]; then
    echo "❌ Type checking issues found!"
    exit 1
fi

# Generate coverage report
echo ""
echo "📊 Test Coverage Report:"
python -m pytest --cov=src --cov-report=term-missing tests/unit/ > /dev/null 2>&1

echo ""
echo "✅ All tests and quality checks passed!"
echo ""
echo "📁 Coverage report available at: htmlcov/index.html"
echo "🔍 Open it in your browser to see detailed coverage"

# Optional: Run slow or API tests if requested
if [ "$1" = "--all" ]; then
    echo ""
    echo "🐌 Running slow and API tests (requires API keys)..."
    python -m pytest tests/ -v
fi

if [ "$1" = "--api" ]; then
    echo ""
    echo "🌐 Running API tests (requires API keys)..."
    python -m pytest tests/ -v -m "api"
fi

echo ""
echo "🎉 Test run completed!"