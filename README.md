# Shorts Video Generator MCP Server

YouTube Shorts 비디오 생성을 위한 Model Context Protocol (MCP) 서버입니다.

## 🚀 빠른 시작

### Claude Desktop에서 사용

Claude Desktop의 `mcp.json` 설정 파일에 다음을 추가:

```json
{
  "mcpServers": {
    "shorts-video-generator": {
      "command": "npx",
      "args": ["-y", "shorts-video-generator-mcp@latest"],
      "env": {
        "GOOGLE_API_KEY": "your-google-api-key",
        "REPLICATE_API_TOKEN": "your-replicate-token",
        "FAL_API_KEY": "your-fal-api-key",
        "ELEVENLABS_API_KEY": "your-elevenlabs-key",
        "S3_ACCESS_KEY_ID": "your-s3-key",
        "S3_SECRET_ACCESS_KEY": "your-s3-secret",
        "S3_BUCKET_NAME": "your-s3-bucket"
      }
    }
  }
}
```

### 직접 실행

```bash
# 전역 설치
npm install -g shorts-video-generator-mcp

# 환경 변수 설정
export GOOGLE_API_KEY="your-google-api-key"
export REPLICATE_API_TOKEN="your-replicate-token"
export FAL_API_KEY="your-fal-api-key"
export ELEVENLABS_API_KEY="your-elevenlabs-key"

# 실행
shorts-video-mcp
```

또는 npx로 직접:

```bash
npx shorts-video-generator-mcp
```

## 🛠️ 사용 가능한 도구

1. **generate_story_scenes**
   - 스토리를 6개의 시각적 장면으로 변환
   - 각 장면은 3-4초 분량으로 최적화

2. **generate_ai_image**
   - 텍스트 프롬프트에서 AI 이미지 생성
   - 9:16 세로 비율 (Shorts용)

3. **edit_ai_image**
   - 기존 이미지를 텍스트 프롬프트로 편집

4. **generate_video_from_image**
   - 이미지에서 5초 비디오 생성
   - 자연스러운 모션과 전환 효과

5. **generate_narration**
   - 텍스트를 자연스러운 음성으로 변환
   - 다양한 음성 옵션 지원

6. **render_final_video**
   - 모든 비디오 클립을 최종 Shorts로 합성
   - 나레이션과 배경음악 추가

## 📋 요구사항

### 시스템 요구사항
- **Node.js**: 16.0.0 이상
- **Python**: 3.8 이상
- **pip**: Python 패키지 관리자

### API 키 (필수)
- **Google Gemini API**: 스토리 장면 생성
- **Replicate API**: AI 이미지 생성
- **FAL.ai API**: 비디오 생성
- **ElevenLabs API**: 음성 합성

### 선택사항
- **AWS S3**: 파일 저장 (로컬 저장도 지원)

## 🔧 설정

### 환경 변수

| 변수명 | 설명 | 필수 |
|--------|------|------|
| `GOOGLE_API_KEY` | Google Gemini API 키 | ✅ |
| `REPLICATE_API_TOKEN` | Replicate API 토큰 | ✅ |
| `FAL_API_KEY` | FAL.ai API 키 | ✅ |
| `ELEVENLABS_API_KEY` | ElevenLabs API 키 | ✅ |
| `S3_ACCESS_KEY_ID` | AWS S3 액세스 키 | ❌ |
| `S3_SECRET_ACCESS_KEY` | AWS S3 시크릿 키 | ❌ |
| `S3_BUCKET_NAME` | S3 버킷 이름 | ❌ |
| `S3_REGION` | S3 리전 (기본: ap-northeast-2) | ❌ |
| `LOG_LEVEL` | 로그 레벨 (기본: INFO) | ❌ |

### API 키 획득 방법

1. **Google Gemini API**
   - [Google AI Studio](https://makersuite.google.com/app/apikey) 방문
   - API 키 생성

2. **Replicate API**
   - [Replicate](https://replicate.com) 계정 생성
   - API 토큰 발급

3. **FAL.ai API**
   - [FAL.ai](https://fal.ai) 계정 생성
   - API 키 발급

4. **ElevenLabs API**
   - [ElevenLabs](https://elevenlabs.io) 계정 생성
   - API 키 발급

## 🎬 사용 예제

### Claude Desktop에서 사용

```
사용자: "귀여운 고양이가 모험을 떠나는 이야기로 YouTube Shorts를 만들어 줘"

Claude: 스토리 장면을 생성하겠습니다...
[generate_story_scenes 도구 사용]

각 장면의 이미지를 생성하겠습니다...
[generate_ai_image 도구 사용]

이미지들을 비디오로 변환하겠습니다...
[generate_video_from_image 도구 사용]

나레이션을 생성하겠습니다...
[generate_narration 도구 사용]

최종 비디오를 렌더링하겠습니다...
[render_final_video 도구 사용]

✅ YouTube Shorts 비디오가 완성되었습니다!
```

## 🐛 문제 해결

### 일반적인 오류

1. **Python을 찾을 수 없음**
   ```bash
   # Ubuntu/Debian
   sudo apt update && sudo apt install python3 python3-pip
   
   # macOS
   brew install python3
   ```

2. **패키지 설치 실패**
   ```bash
   # pip 업그레이드
   python3 -m pip install --upgrade pip
   
   # 수동 설치
   cd python-server
   pip install -r requirements.txt
   ```

3. **권한 오류 (Linux/macOS)**
   ```bash
   # 실행 권한 추가
   chmod +x /usr/local/lib/node_modules/shorts-video-generator-mcp/bin/shorts-video-mcp.js
   ```

### 로그 확인

```bash
# 디버그 모드로 실행
LOG_LEVEL=DEBUG npx shorts-video-generator-mcp
```

## 📊 성능 최적화

- **첫 실행**: Python 의존성 설치로 시간이 걸릴 수 있음
- **캐시 활용**: 이미지와 비디오는 로컬/S3에 캐시됨
- **병렬 처리**: 여러 장면 동시 생성으로 속도 향상

## 📄 라이선스

MIT License

## 🤝 기여

이슈와 풀 리퀘스트를 환영합니다!

## 📞 지원

- GitHub Issues: 버그 리포트 및 기능 요청
- 문서: 이 README 참조