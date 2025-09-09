# 🚀 YouTube Shorts MCP Server - AWS EC2 배포 가이드

## 📋 배포 완료된 통합 시스템

이 프로젝트는 **Replicate Kling v2.1으로 업그레이드된** YouTube Shorts 자동 생성 MCP 서버입니다.

### ✅ 핵심 업그레이드 사항

1. **🆕 Replicate Kling v2.1 통합**: FAL.ai에서 Replicate으로 비디오 생성 엔진 교체
2. **📈 향상된 비디오 품질**: 최신 Kling v2.1 모델로 고품질 영상 생성
3. **⚙️ 유연한 설정**: 5초/10초 비디오, standard/pro 모드 지원
4. **🔄 완전한 파이프라인**: 스토리 → 이미지 → 비디오 → 렌더링 완전 자동화

## 🏗️ 시스템 아키텍처

```
┌─────────────────────────────────────────────────────────────┐
│                    AWS EC2 Instance                         │
│              (Replicate Kling v2.1 기반)                     │
├─────────────────────────────────────────────────────────────┤
│  ┌─────────────┐  ┌──────────────┐  ┌─────────────┐          │
│  │    Nginx    │  │     n8n      │  │  MCP Server │          │
│  │   (80/443)  │  │   (5678)     │  │   (8080)    │          │
│  │             │  │              │  │  Kling v2.1 │          │
│  └─────────────┘  └──────────────┘  └─────────────┘          │
│  ┌─────────────┐  ┌──────────────────────────────┐          │
│  │ PostgreSQL  │  │           Redis              │          │
│  │   (5432)    │  │           (6379)             │          │
│  │             │  │                              │          │
│  └─────────────┘  └──────────────────────────────┘          │
└─────────────────────────────────────────────────────────────┘
```

## 📁 EC2 배포용 파일 구조

### ✅ 포함된 필수 파일들:

```
youtube-nano/
├── python-server/                 # 🔥 핵심 MCP 서버 (Replicate Kling v2.1)
│   ├── src/
│   │   ├── infrastructure/
│   │   │   └── api_clients/
│   │   │       └── replicate_client.py  # 🆕 Kling v2.1 통합
│   │   ├── mcp_server/
│   │   │   ├── server.py           # 🔄 업데이트된 MCP 서버
│   │   │   └── tools/
│   │   │       └── video_generator.py   # 🆕 Replicate 기반 비디오 생성
│   │   └── utils/
│   └── requirements.txt            # Python 의존성
├── docker/                        # 🐳 Docker 설정
│   ├── Dockerfile
│   ├── docker-compose.yml
│   ├── docker-compose.prod.yml
│   └── docker-compose.simple.yml
├── scripts/                       # 🛠️ 유틸리티 스크립트
├── deploy-to-ec2.sh               # 🚀 EC2 배포 스크립트  
├── deploy-docker.sh               # 🐳 Docker 배포 스크립트
├── .env.example                   # ⚙️ 환경변수 템플릿
├── .dockerignore                  # 🧹 Docker 빌드 최적화
└── EC2_DEPLOYMENT_GUIDE.md        # 📖 이 가이드
```

### ❌ 제외된 개발/테스트 파일들:

- `test-*.py` (16개 테스트 파일)
- `mcp-*.json` (설정 테스트 파일들) 
- `node_modules/` (runtime 재설치)
- `*.md` (문서 파일들, 이 가이드 제외)
- `.DS_Store`, 로그 파일들

## 🚀 EC2 배포 단계

### 1단계: EC2 인스턴스 준비

```bash
# EC2 접속
ssh -i your-key-pair.pem ubuntu@your-ec2-ip

# 시스템 업데이트
sudo apt update && sudo apt upgrade -y

# Docker 설치
curl -fsSL https://get.docker.com -o get-docker.sh
sudo sh get-docker.sh
sudo usermod -aG docker ubuntu

# Docker Compose 설치
sudo curl -L "https://github.com/docker/compose/releases/latest/download/docker-compose-$(uname -s)-$(uname -m)" -o /usr/local/bin/docker-compose
sudo chmod +x /usr/local/bin/docker-compose
```

### 2단계: 프로젝트 배포

```bash
# GitHub에서 클론
git clone https://github.com/RyuSeungho/youtube-nano.git
cd youtube-nano

# 환경변수 설정
cp .env.example .env
nano .env
```

### 3단계: 환경변수 설정

```bash
# .env 파일에 실제 API 키 설정
# Replicate Kling v2.1 API
REPLICATE_API_TOKEN=your_actual_replicate_token

# Google Gemini API (스토리 생성)
GOOGLE_API_KEY=your_actual_google_api_key

# FAL.ai API (이미지 편집)
FAL_API_KEY=your_actual_fal_api_key

# ElevenLabs API (음성 생성)
ELEVENLABS_API_KEY=your_actual_elevenlabs_key

# AWS S3 설정
S3_ACCESS_KEY_ID=your_aws_access_key
S3_SECRET_ACCESS_KEY=your_aws_secret_key
S3_BUCKET_NAME=your_s3_bucket_name
S3_REGION=ap-northeast-2
```

### 4단계: Docker 배포

```bash
# 배포 스크립트 실행
chmod +x deploy-docker.sh
./deploy-docker.sh

# 또는 수동 배포
cd docker
docker-compose -f docker-compose.prod.yml up -d --build
```

### 5단계: 서비스 확인

```bash
# 컨테이너 상태 확인
docker ps

# MCP 서버 로그 확인
docker logs shorts-mcp-server

# 서비스 테스트
curl http://localhost:8080/health
```

## 🔧 AWS EC2 보안 그룹 설정

```bash
# EC2 Console에서 보안 그룹 편집
# Inbound Rules에 다음 포트 추가:

# SSH 접근
22    TCP    SSH용 (관리용)

# HTTP/HTTPS
80    TCP    HTTP (선택사항)
443   TCP    HTTPS (선택사항)

# MCP 서버
8080  TCP    MCP Server API
```

## 🔗 서비스 접속 정보

### MCP 서버 엔드포인트:
- **Health Check**: `http://your-ec2-ip:8080/health`
- **API Base**: `http://your-ec2-ip:8080/`

### MCP 도구들:
1. `generate_story_scenes` - 스토리를 6개 장면으로 분할
2. `generate_ai_image` - Replicate Flux로 이미지 생성
3. `generate_video_from_image` - 🆕 Replicate Kling v2.1으로 비디오 생성
4. `generate_narration` - ElevenLabs로 음성 생성
5. `render_final_video` - FFmpeg로 최종 비디오 렌더링

## 🧪 테스트 및 검증

### 1. MCP 서버 기본 테스트

```bash
# 컨테이너 내부 테스트
docker exec -it shorts-mcp-server python -c "
from src.mcp_server.server import ShortsVideoMCPServer
print('✅ MCP 서버 초기화 성공')
"
```

### 2. Replicate Kling v2.1 연결 테스트

```bash
# Replicate API 연결 확인
docker exec -it shorts-mcp-server python -c "
from src.infrastructure.api_clients.replicate_client import ReplicateClient
client = ReplicateClient()
print('✅ Replicate Kling v2.1 클라이언트 초기화 성공')
print(f'지원 모드: {client.get_supported_video_modes()}')
print(f'지원 길이: {client.get_supported_video_durations()}')
"
```

## ⚙️ Claude Desktop 연결

### MCP 설정 파일 생성
`~/.claude_desktop_config/mcp_settings.json`:

```json
{
  "mcpServers": {
    "shorts-video-generator": {
      "command": "python",
      "args": ["-m", "src.mcp_server.server"],
      "cwd": "/path/to/local/youtube-nano/python-server",
      "env": {
        "PYTHONPATH": "/path/to/local/youtube-nano/python-server"
      }
    }
  }
}
```

## 📊 모니터링 및 로그

### 로그 확인
```bash
# 실시간 로그 모니터링
docker logs -f shorts-mcp-server

# 특정 기간 로그
docker logs --since="1h" shorts-mcp-server

# 에러 로그만 필터링
docker logs shorts-mcp-server 2>&1 | grep -i error
```

### 리소스 모니터링
```bash
# Docker 컨테이너 리소스 사용량
docker stats

# 시스템 리소스
htop
df -h
free -h
```

## 🔄 업데이트 및 재배포

```bash
# 코드 업데이트
git pull origin main

# 컨테이너 재빌드
docker-compose -f docker/docker-compose.prod.yml down
docker-compose -f docker/docker-compose.prod.yml up -d --build

# 또는 스크립트 사용
./deploy-docker.sh
```

## ⚠️ 문제 해결

### 1. 컨테이너 시작 실패
```bash
# 로그 확인
docker logs shorts-mcp-server

# 환경변수 확인
docker exec shorts-mcp-server env | grep -E "(REPLICATE|GOOGLE|FAL|ELEVENLABS)"
```

### 2. API 키 오류
```bash
# API 키 유효성 확인
# Replicate API 테스트
curl -H "Authorization: Bearer $REPLICATE_API_TOKEN" https://api.replicate.com/v1/models

# Google API 테스트  
curl "https://generativelanguage.googleapis.com/v1/models?key=$GOOGLE_API_KEY"
```

### 3. 메모리 부족
```bash
# EC2 인스턴스 크기 업그레이드 고려
# t3.micro → t3.small → t3.medium

# Docker 메모리 정리
docker system prune -f
```

## 🎯 프로덕션 권장사항

### EC2 인스턴스 사양
- **최소**: t3.small (2 vCPU, 2GB RAM)
- **권장**: t3.medium (2 vCPU, 4GB RAM)  
- **고성능**: t3.large (2 vCPU, 8GB RAM)

### 보안 강화
```bash
# 자동 보안 업데이트
sudo apt install unattended-upgrades

# 방화벽 설정
sudo ufw enable
sudo ufw allow 22
sudo ufw allow 8080
```

### 백업 설정
```bash
# 자동 백업 스크립트 설정
./scripts/setup-backup.sh

# 정기 백업 cron 작업
crontab -e
# 0 2 * * * /home/ubuntu/youtube-nano/scripts/backup.sh
```

## 🎉 배포 완료!

**축하합니다!** Replicate Kling v2.1이 통합된 YouTube Shorts MCP 서버가 AWS EC2에 성공적으로 배포되었습니다.

### 📋 다음 단계:
1. **Claude Desktop 연결**: MCP 설정으로 AI 어시스턴트 연결
2. **비디오 생성 테스트**: 스토리부터 최종 비디오까지 전체 파이프라인 확인
3. **자동화 구축**: 정기적인 콘텐츠 생성 워크플로우 설정
4. **모니터링**: 시스템 상태 및 성능 지속 관찰

🚀 **이제 최첨단 AI 기술로 YouTube Shorts를 자동 생성할 수 있습니다!**
