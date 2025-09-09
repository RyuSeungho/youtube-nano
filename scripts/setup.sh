#!/bin/bash

echo "🚀 Setting up Shorts Video MCP Server development environment..."

# Check if Python 3.11+ is available
python_version=$(python3 --version 2>&1 | cut -d' ' -f2)
required_version="3.11"

if [ "$(printf '%s\n' "$required_version" "$python_version" | sort -V | head -n1)" != "$required_version" ]; then
    echo "❌ Python 3.11+ is required. Found: $python_version"
    exit 1
fi

echo "✅ Python version check passed: $python_version"

# Create virtual environment
if [ ! -d "venv" ]; then
    echo "📦 Creating Python virtual environment..."
    python3 -m venv venv
else
    echo "📦 Virtual environment already exists"
fi

# Activate virtual environment
echo "🔄 Activating virtual environment..."
source venv/bin/activate

# Upgrade pip
echo "⬆️  Upgrading pip..."
pip install --upgrade pip

# Install dependencies
echo "📦 Installing production dependencies..."
pip install -r requirements.txt

echo "📦 Installing development dependencies..."
pip install -r requirements-dev.txt

# Create environment file if it doesn't exist
if [ ! -f .env ]; then
    echo "📝 Creating .env file from template..."
    cp .env.example .env
    echo "⚠️  Please update .env file with your actual API keys"
else
    echo "📝 .env file already exists"
fi

# Create logs directory
mkdir -p logs

# Run initial tests to verify setup
echo "🧪 Running initial tests..."
python -m pytest tests/unit/test_tools/test_server_basic.py -v

# Check if Docker is available
if command -v docker &> /dev/null; then
    echo "🐳 Docker is available"
    if command -v docker-compose &> /dev/null; then
        echo "🐳 Docker Compose is available"
        echo "💡 You can run: docker-compose -f docker/docker-compose.yml up"
    fi
else
    echo "⚠️  Docker not found. Install Docker for container support."
fi

echo ""
echo "✅ Setup completed successfully!"
echo ""
echo "🎯 Next steps:"
echo "   1. Update .env file with your API keys"
echo "   2. Run tests: python -m pytest"
echo "   3. Start server: python -m src.mcp_server.server"
echo "   4. Or use Docker: cd docker && docker-compose up"
echo ""