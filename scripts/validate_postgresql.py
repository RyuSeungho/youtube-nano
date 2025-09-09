#!/usr/bin/env python3
"""
PostgreSQL integration validation script for MCP Server.
"""
import asyncio
import sys
import os
import traceback

# Add the src directory to Python path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

from src.infrastructure.database.postgres_client import get_db_client, close_db_client
from src.infrastructure.config.settings import get_settings


async def validate_postgresql_integration():
    """Validate PostgreSQL integration for MCP Server."""
    print("🔍 PostgreSQL 통합 검증 시작")
    print("=" * 50)
    
    settings = get_settings()
    print(f"📊 설정 정보:")
    print(f"  - Database URL: {settings.database_url}")
    print(f"  - MCP Schema: {settings.MCP_DB_SCHEMA}")
    print(f"  - Pool Size: {settings.DB_POOL_SIZE}")
    print()
    
    try:
        # 1. Database connection test
        print("1️⃣ 데이터베이스 연결 테스트...")
        db_client = await get_db_client()
        print("✅ 데이터베이스 연결 성공")
        
        # 2. Schema verification
        print("\n2️⃣ 스키마 확인...")
        async with db_client.get_connection() as conn:
            result = await conn.fetchval(
                "SELECT COUNT(*) FROM information_schema.schemata WHERE schema_name = $1",
                settings.MCP_DB_SCHEMA
            )
            if result > 0:
                print(f"✅ 스키마 '{settings.MCP_DB_SCHEMA}' 존재함")
            else:
                print(f"❌ 스키마 '{settings.MCP_DB_SCHEMA}' 없음")
                return False
        
        # 3. Tables verification
        print("\n3️⃣ 테이블 확인...")
        expected_tables = [
            "video_generation_jobs",
            "mcp_sessions", 
            "mcp_cache"
        ]
        
        async with db_client.get_connection() as conn:
            for table in expected_tables:
                result = await conn.fetchval(
                    f"""
                    SELECT COUNT(*) FROM information_schema.tables 
                    WHERE table_schema = $1 AND table_name = $2
                    """,
                    settings.MCP_DB_SCHEMA, table
                )
                if result > 0:
                    print(f"✅ 테이블 '{table}' 존재함")
                else:
                    print(f"❌ 테이블 '{table}' 없음")
                    return False
        
        # 4. Cache functionality test
        print("\n4️⃣ 캐시 기능 테스트...")
        test_key = "test_cache_key"
        test_value = {"message": "PostgreSQL integration test", "timestamp": "2025-01-09"}
        
        # Set cache
        success = await db_client.set_cache(test_key, test_value, ttl_seconds=300)
        if success:
            print("✅ 캐시 저장 성공")
        else:
            print("❌ 캐시 저장 실패")
            return False
        
        # Get cache
        retrieved_value = await db_client.get_cache(test_key)
        if retrieved_value == test_value:
            print("✅ 캐시 조회 성공")
        else:
            print(f"❌ 캐시 조회 실패: {retrieved_value}")
            return False
        
        # 5. Job storage test
        print("\n5️⃣ 작업 저장 테스트...")
        test_job_id = "test_job_123"
        test_job_data = {
            "prompt": "Test image generation",
            "parameters": {"width": 1024, "height": 1024}
        }
        
        # Store job
        success = await db_client.store_job(test_job_id, "image_generation", test_job_data)
        if success:
            print("✅ 작업 저장 성공")
        else:
            print("❌ 작업 저장 실패")
            return False
        
        # Retrieve job
        job_info = await db_client.get_job(test_job_id)
        if job_info and job_info['job_id'] == test_job_id:
            print("✅ 작업 조회 성공")
        else:
            print(f"❌ 작업 조회 실패: {job_info}")
            return False
        
        # Update job status
        success = await db_client.update_job_status(
            test_job_id, 
            "completed", 
            {"result_url": "https://example.com/result.jpg"},
            None
        )
        if success:
            print("✅ 작업 상태 업데이트 성공")
        else:
            print("❌ 작업 상태 업데이트 실패")
            return False
        
        # 6. Cleanup test data
        print("\n6️⃣ 테스트 데이터 정리...")
        async with db_client.get_connection() as conn:
            # Clean up test cache
            await conn.execute(
                f"DELETE FROM {settings.MCP_DB_SCHEMA}.mcp_cache WHERE cache_key = $1",
                test_key
            )
            # Clean up test job
            await conn.execute(
                f"DELETE FROM {settings.MCP_DB_SCHEMA}.video_generation_jobs WHERE job_id = $1",
                test_job_id
            )
        print("✅ 테스트 데이터 정리 완료")
        
        # 7. Final cleanup
        await close_db_client()
        
        print("\n" + "=" * 50)
        print("🎉 PostgreSQL 통합 검증 완료!")
        print("✅ 모든 테스트 통과 - MCP 서버가 PostgreSQL과 정상적으로 연동됩니다.")
        return True
        
    except Exception as e:
        print(f"\n❌ 검증 중 오류 발생: {str(e)}")
        print("\n📋 상세 오류 정보:")
        traceback.print_exc()
        
        # Cleanup on error
        try:
            await close_db_client()
        except:
            pass
        
        return False


async def main():
    """Main function."""
    success = await validate_postgresql_integration()
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    asyncio.run(main())