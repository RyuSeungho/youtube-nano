# Docker Deploy Script for EC2
# This is a copy from the original MCP server repository

#!/bin/bash

# YouTube Shorts MCP Server 배포 스크립트
set -e

echo "🚀 YouTube Shorts MCP Server 배포 시작"
echo "====================================="

# 환경 확인
if [ ! -f ".env" ]; then
    echo "❌ .env 파일이 없습니다. .env.example을 복사하여 .env 파일을 생성하고 API 키를 설정하세요."
    exit 1
fi

# Docker와 Docker Compose 설치 확인
if ! command -v docker &> /dev/null; then
    echo "❌ Docker가 설치되지 않았습니다. Docker를 먼저 설치하세요."
    exit 1
fi

if ! command -v docker compose &> /dev/null; then
    echo "❌ Docker Compose가 설치되지 않았습니다. Docker Compose를 먼저 설치하세요."
    exit 1
fi

# 로그 디렉토리 생성
mkdir -p logs
chmod 755 logs

echo "📋 배포 옵션을 선택하세요:"
echo "1) 개발 모드 (docker-compose.yml)"
echo "2) 간단한 프로덕션 모드 (docker-compose.simple.yml)"
echo "3) 완전한 프로덕션 모드 (docker-compose.prod.yml)"
read -p "선택 (1-3): " choice

case $choice in
    1)
        COMPOSE_FILE="docker/docker-compose.yml"
        echo "📦 개발 모드로 배포합니다..."
        ;;
    2)
        COMPOSE_FILE="docker/docker-compose.simple.yml"
        echo "📦 간단한 프로덕션 모드로 배포합니다..."
        ;;
    3)
        COMPOSE_FILE="docker/docker-compose.prod.yml"
        echo "📦 완전한 프로덕션 모드로 배포합니다..."
        ;;
    *)
        echo "❌ 잘못된 선택입니다."
        exit 1
        ;;
esac

echo "🏗️  Docker 이미지 빌드 중..."
docker compose -f $COMPOSE_FILE build

echo "🚀 서비스 시작 중..."
docker compose -f $COMPOSE_FILE up -d

echo "⏳ 서비스가 시작될 때까지 잠시 기다립니다..."
sleep 10

echo "📊 서비스 상태 확인 중..."
docker compose -f $COMPOSE_FILE ps

echo ""
echo "✅ 배포 완료!"
echo ""
echo "📋 유용한 명령어들:"
echo "   • 로그 보기: docker compose -f $COMPOSE_FILE logs -f"
echo "   • 서비스 중지: docker compose -f $COMPOSE_FILE down"
echo "   • 서비스 재시작: docker compose -f $COMPOSE_FILE restart"
echo "   • 상태 확인: docker compose -f $COMPOSE_FILE ps"
echo ""

# 테스트 실행
read -p "🧪 서버 테스트를 실행하시겠습니까? (y/N): " test_choice
if [[ $test_choice =~ ^[Yy]$ ]]; then
    echo "🧪 MCP 서버 테스트 실행 중..."
    
    # 테스트 스크립트가 있다면 실행
    if [ -f "test_server.py" ]; then
        python test_server.py
    else
        echo "📝 테스트 스크립트가 없습니다. Docker 로그를 확인하세요:"
        docker compose -f $COMPOSE_FILE logs --tail=50 shorts-mcp-server
    fi
fi

echo ""
echo "🎉 배포가 성공적으로 완료되었습니다!"
echo ""
echo "💡 다음 단계:"
echo "   1. .env 파일에 실제 API 키들을 설정하세요"
echo "   2. 방화벽에서 포트 8080을 허용하세요"
echo "   3. Claude Desktop에서 MCP 서버를 연결하세요"
echo ""