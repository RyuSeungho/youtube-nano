#!/usr/bin/env python3
"""
Test MCP server connection using stdio protocol.
This script simulates how Claude Desktop would connect to the MCP server.
"""
import asyncio
import json
import subprocess
import sys
from pathlib import Path

async def test_mcp_stdio_connection():
    """Test MCP server connection via stdio."""
    print("🔍 MCP 서버 stdio 연결 테스트 시작")
    print("=" * 50)
    
    try:
        # Use docker exec to run the MCP server
        cmd = [
            "docker", "exec", "-i", "shorts-mcp-server",
            "python", "-m", "src.mcp_server.server"
        ]
        
        print(f"📝 실행 명령어: {' '.join(cmd)}")
        
        # Start the MCP server process
        process = await asyncio.create_subprocess_exec(
            *cmd,
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE
        )
        
        print("🚀 MCP 서버 프로세스 시작됨")
        
        # Send MCP initialization message
        init_message = {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {
                "protocolVersion": "2024-11-05",
                "capabilities": {
                    "roots": {
                        "listChanged": True
                    },
                    "sampling": {}
                },
                "clientInfo": {
                    "name": "test-client",
                    "version": "1.0.0"
                }
            }
        }
        
        # Send message to server
        message_str = json.dumps(init_message) + "\n"
        print(f"📤 초기화 메시지 전송: {message_str.strip()}")
        
        process.stdin.write(message_str.encode())
        await process.stdin.drain()
        
        # Wait for response with timeout
        try:
            # Read response
            response_bytes = await asyncio.wait_for(
                process.stdout.readline(), 
                timeout=10.0
            )
            
            response_str = response_bytes.decode().strip()
            print(f"📥 서버 응답 수신: {response_str}")
            
            # Parse JSON response
            try:
                response_data = json.loads(response_str)
                
                if "result" in response_data:
                    print("✅ MCP 서버 초기화 성공!")
                    print(f"   - Protocol Version: {response_data.get('result', {}).get('protocolVersion', 'N/A')}")
                    print(f"   - Server Name: {response_data.get('result', {}).get('serverInfo', {}).get('name', 'N/A')}")
                    
                    # Test tools listing
                    tools_message = {
                        "jsonrpc": "2.0",
                        "id": 2,
                        "method": "tools/list",
                        "params": {}
                    }
                    
                    tools_str = json.dumps(tools_message) + "\n"
                    print(f"📤 도구 목록 요청: {tools_str.strip()}")
                    
                    process.stdin.write(tools_str.encode())
                    await process.stdin.drain()
                    
                    # Read tools response
                    tools_response_bytes = await asyncio.wait_for(
                        process.stdout.readline(),
                        timeout=5.0
                    )
                    
                    tools_response_str = tools_response_bytes.decode().strip()
                    print(f"📥 도구 목록 응답: {tools_response_str}")
                    
                    tools_data = json.loads(tools_response_str)
                    if "result" in tools_data:
                        tools = tools_data["result"].get("tools", [])
                        print(f"✅ 도구 목록 조회 성공! ({len(tools)}개 도구)")
                        for tool in tools[:3]:  # Show first 3 tools
                            print(f"   - {tool.get('name', 'N/A')}: {tool.get('description', 'N/A')}")
                        if len(tools) > 3:
                            print(f"   ... 및 {len(tools) - 3}개 추가 도구")
                    
                    return True
                    
                elif "error" in response_data:
                    print(f"❌ MCP 서버 오류: {response_data['error']}")
                    return False
                else:
                    print(f"⚠️  예상치 못한 응답: {response_data}")
                    return False
                    
            except json.JSONDecodeError as e:
                print(f"❌ JSON 파싱 오류: {e}")
                print(f"   원본 응답: {response_str}")
                return False
                
        except asyncio.TimeoutError:
            print("❌ 서버 응답 시간 초과 (10초)")
            return False
            
    except subprocess.SubprocessError as e:
        print(f"❌ Docker 실행 오류: {e}")
        return False
    except Exception as e:
        print(f"❌ 연결 테스트 중 오류: {e}")
        return False
    finally:
        # Cleanup
        try:
            if 'process' in locals():
                process.terminate()
                await process.wait()
        except:
            pass

def test_docker_container_status():
    """Test if the MCP server container is running."""
    print("\n🐳 Docker 컨테이너 상태 확인")
    
    try:
        result = subprocess.run(
            ["docker", "compose", "ps", "shorts-mcp-server", "--format", "{{.State}}"],
            capture_output=True,
            text=True,
            cwd="/home/ubuntu/n8n-docker"  # Adjust path as needed
        )
        
        if result.returncode == 0:
            status = result.stdout.strip()
            if "running" in status.lower():
                print("✅ MCP 서버 컨테이너 정상 실행 중")
                return True
            else:
                print(f"❌ MCP 서버 컨테이너 상태: {status}")
                return False
        else:
            print(f"❌ Docker compose 명령어 실행 실패: {result.stderr}")
            return False
            
    except Exception as e:
        print(f"❌ Docker 상태 확인 중 오류: {e}")
        return False

def test_docker_logs():
    """Check recent MCP server logs."""
    print("\n📋 MCP 서버 로그 확인")
    
    try:
        result = subprocess.run(
            ["docker", "compose", "logs", "--tail=20", "shorts-mcp-server"],
            capture_output=True,
            text=True,
            cwd="/home/ubuntu/n8n-docker"  # Adjust path as needed
        )
        
        if result.returncode == 0:
            print("📄 최근 로그:")
            print("-" * 40)
            print(result.stdout)
            print("-" * 40)
            return True
        else:
            print(f"❌ 로그 조회 실패: {result.stderr}")
            return False
            
    except Exception as e:
        print(f"❌ 로그 확인 중 오류: {e}")
        return False

async def main():
    """Main test function."""
    print("🔧 MCP 서버 연결 및 상태 종합 테스트")
    print("=" * 60)
    
    # 1. Container status
    container_ok = test_docker_container_status()
    
    # 2. Check logs
    test_docker_logs()
    
    # 3. Test stdio connection
    if container_ok:
        connection_ok = await test_mcp_stdio_connection()
    else:
        connection_ok = False
        print("\n❌ 컨테이너가 실행되지 않아 연결 테스트를 건너뜁니다.")
    
    # Summary
    print("\n" + "=" * 60)
    print("📊 테스트 결과 요약:")
    print(f"   - Docker 컨테이너: {'✅ 정상' if container_ok else '❌ 문제'}")
    print(f"   - MCP stdio 연결: {'✅ 정상' if connection_ok else '❌ 문제'}")
    
    if container_ok and connection_ok:
        print("\n🎉 MCP 서버가 정상적으로 작동합니다!")
        print("   Claude Desktop에서 연결을 시도해보세요.")
        return True
    else:
        print("\n⚠️  문제가 발견되었습니다. 로그를 확인하고 해결하세요.")
        return False

if __name__ == "__main__":
    try:
        success = asyncio.run(main())
        sys.exit(0 if success else 1)
    except KeyboardInterrupt:
        print("\n\n⚠️  사용자에 의해 중단됨")
        sys.exit(1)