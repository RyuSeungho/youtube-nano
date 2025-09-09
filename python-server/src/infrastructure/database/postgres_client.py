"""
PostgreSQL client for MCP Server database operations.
"""
import asyncio
import asyncpg
from typing import Optional, Dict, Any, List
from contextlib import asynccontextmanager

from src.infrastructure.config.settings import get_settings
from src.utils.logger import get_logger


class PostgreSQLClient:
    """PostgreSQL client for MCP server operations."""
    
    def __init__(self):
        self.settings = get_settings()
        self.logger = get_logger(__name__, self.settings.LOG_LEVEL)
        self.pool: Optional[asyncpg.Pool] = None
    
    async def initialize(self):
        """Initialize database connection pool."""
        try:
            self.pool = await asyncpg.create_pool(
                self.settings.database_url,
                min_size=1,
                max_size=self.settings.DB_POOL_SIZE,
                command_timeout=60
            )
            
            # Create schema if it doesn't exist
            await self.ensure_schema_exists()
            await self.ensure_tables_exist()
            
            self.logger.info("PostgreSQL connection pool initialized")
            
        except Exception as e:
            self.logger.error(f"Failed to initialize PostgreSQL pool: {e}")
            raise
    
    async def close(self):
        """Close database connection pool."""
        if self.pool:
            await self.pool.close()
            self.logger.info("PostgreSQL connection pool closed")
    
    async def ensure_schema_exists(self):
        """Ensure MCP schema exists in the database."""
        if not self.pool:
            raise RuntimeError("Database pool not initialized")
        
        try:
            async with self.pool.acquire() as conn:
                await conn.execute(
                    f"CREATE SCHEMA IF NOT EXISTS {self.settings.MCP_DB_SCHEMA}"
                )
                self.logger.info(f"Schema {self.settings.MCP_DB_SCHEMA} ready")
        except Exception as e:
            self.logger.error(f"Failed to create schema: {e}")
            raise
    
    async def ensure_tables_exist(self):
        """Create necessary tables for MCP server operations."""
        if not self.pool:
            raise RuntimeError("Database pool not initialized")
        
        schema = self.settings.MCP_DB_SCHEMA
        
        # Job tracking table for video generation tasks
        job_table_sql = f"""
        CREATE TABLE IF NOT EXISTS {schema}.video_generation_jobs (
            id SERIAL PRIMARY KEY,
            job_id VARCHAR(255) UNIQUE NOT NULL,
            job_type VARCHAR(50) NOT NULL,
            status VARCHAR(50) NOT NULL DEFAULT 'pending',
            input_data JSONB NOT NULL,
            result_data JSONB,
            error_message TEXT,
            created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
            updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
            completed_at TIMESTAMP WITH TIME ZONE
        );
        """
        
        # Index for faster job lookups
        job_index_sql = f"""
        CREATE INDEX IF NOT EXISTS idx_video_jobs_job_id 
        ON {schema}.video_generation_jobs(job_id);
        """
        
        # Session storage table (replaces Redis session functionality)
        session_table_sql = f"""
        CREATE TABLE IF NOT EXISTS {schema}.mcp_sessions (
            session_id VARCHAR(255) PRIMARY KEY,
            session_data JSONB NOT NULL,
            expires_at TIMESTAMP WITH TIME ZONE NOT NULL,
            created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
            updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
        );
        """
        
        # Cache table (replaces Redis cache functionality)
        cache_table_sql = f"""
        CREATE TABLE IF NOT EXISTS {schema}.mcp_cache (
            cache_key VARCHAR(255) PRIMARY KEY,
            cache_value JSONB NOT NULL,
            expires_at TIMESTAMP WITH TIME ZONE,
            created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
        );
        """
        
        try:
            async with self.pool.acquire() as conn:
                await conn.execute(job_table_sql)
                await conn.execute(job_index_sql)
                await conn.execute(session_table_sql)
                await conn.execute(cache_table_sql)
                
                self.logger.info("MCP database tables initialized")
        
        except Exception as e:
            self.logger.error(f"Failed to create tables: {e}")
            raise
    
    @asynccontextmanager
    async def get_connection(self):
        """Get database connection from pool."""
        if not self.pool:
            raise RuntimeError("Database pool not initialized")
        
        async with self.pool.acquire() as conn:
            yield conn
    
    async def store_job(self, job_id: str, job_type: str, input_data: Dict[str, Any]) -> bool:
        """Store a video generation job."""
        try:
            async with self.get_connection() as conn:
                await conn.execute(
                    f"""
                    INSERT INTO {self.settings.MCP_DB_SCHEMA}.video_generation_jobs 
                    (job_id, job_type, status, input_data) 
                    VALUES ($1, $2, $3, $4)
                    """,
                    job_id, job_type, 'pending', input_data
                )
                return True
        except Exception as e:
            self.logger.error(f"Failed to store job {job_id}: {e}")
            return False
    
    async def update_job_status(
        self, 
        job_id: str, 
        status: str, 
        result_data: Optional[Dict[str, Any]] = None,
        error_message: Optional[str] = None
    ) -> bool:
        """Update job status and results."""
        try:
            completed_at = "NOW()" if status == 'completed' else None
            async with self.get_connection() as conn:
                await conn.execute(
                    f"""
                    UPDATE {self.settings.MCP_DB_SCHEMA}.video_generation_jobs 
                    SET status = $1, result_data = $2, error_message = $3, 
                        updated_at = NOW(), completed_at = {completed_at or 'NULL'}
                    WHERE job_id = $4
                    """,
                    status, result_data, error_message, job_id
                )
                return True
        except Exception as e:
            self.logger.error(f"Failed to update job {job_id}: {e}")
            return False
    
    async def get_job(self, job_id: str) -> Optional[Dict[str, Any]]:
        """Retrieve job information."""
        try:
            async with self.get_connection() as conn:
                row = await conn.fetchrow(
                    f"""
                    SELECT * FROM {self.settings.MCP_DB_SCHEMA}.video_generation_jobs 
                    WHERE job_id = $1
                    """,
                    job_id
                )
                return dict(row) if row else None
        except Exception as e:
            self.logger.error(f"Failed to get job {job_id}: {e}")
            return None
    
    async def set_cache(self, key: str, value: Any, ttl_seconds: int = 3600) -> bool:
        """Store value in cache with TTL."""
        try:
            expires_at = "NOW() + INTERVAL '%d seconds'" % ttl_seconds
            async with self.get_connection() as conn:
                await conn.execute(
                    f"""
                    INSERT INTO {self.settings.MCP_DB_SCHEMA}.mcp_cache 
                    (cache_key, cache_value, expires_at) 
                    VALUES ($1, $2, {expires_at})
                    ON CONFLICT (cache_key) 
                    DO UPDATE SET cache_value = $2, expires_at = {expires_at}
                    """,
                    key, value
                )
                return True
        except Exception as e:
            self.logger.error(f"Failed to set cache {key}: {e}")
            return False
    
    async def get_cache(self, key: str) -> Optional[Any]:
        """Get value from cache."""
        try:
            async with self.get_connection() as conn:
                row = await conn.fetchrow(
                    f"""
                    SELECT cache_value FROM {self.settings.MCP_DB_SCHEMA}.mcp_cache 
                    WHERE cache_key = $1 
                    AND (expires_at IS NULL OR expires_at > NOW())
                    """,
                    key
                )
                return row['cache_value'] if row else None
        except Exception as e:
            self.logger.error(f"Failed to get cache {key}: {e}")
            return None
    
    async def cleanup_expired_cache(self) -> int:
        """Clean up expired cache entries."""
        try:
            async with self.get_connection() as conn:
                result = await conn.execute(
                    f"""
                    DELETE FROM {self.settings.MCP_DB_SCHEMA}.mcp_cache 
                    WHERE expires_at IS NOT NULL AND expires_at <= NOW()
                    """
                )
                # Extract number from result string like "DELETE 5"
                deleted_count = int(result.split()[-1]) if result.split()[-1].isdigit() else 0
                if deleted_count > 0:
                    self.logger.info(f"Cleaned up {deleted_count} expired cache entries")
                return deleted_count
        except Exception as e:
            self.logger.error(f"Failed to cleanup cache: {e}")
            return 0


# Global database client instance
_db_client: Optional[PostgreSQLClient] = None


async def get_db_client() -> Optional[PostgreSQLClient]:
    """Get singleton database client instance."""
    global _db_client
    if _db_client is None:
        try:
            _db_client = PostgreSQLClient()
            await _db_client.initialize()
        except Exception as e:
            # Log error but don't crash - server can work without database
            logger = get_logger(__name__)
            logger.warning(f"Database initialization failed, server will run without database: {e}")
            return None
    return _db_client


async def close_db_client():
    """Close database client connection."""
    global _db_client
    if _db_client:
        try:
            await _db_client.close()
        except Exception as e:
            logger = get_logger(__name__)
            logger.debug(f"Database close error (ignored): {e}")
        finally:
            _db_client = None