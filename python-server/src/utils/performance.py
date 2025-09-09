"""
Performance monitoring and measurement utilities.
"""
import time
import functools
from typing import Any, Callable, Dict
from src.utils.logger import get_logger

logger = get_logger(__name__)


def measure_execution_time(func: Callable) -> Callable:
    """Decorator to measure function execution time."""
    @functools.wraps(func)
    def wrapper(*args, **kwargs) -> Any:
        start_time = time.time()
        try:
            result = func(*args, **kwargs)
            execution_time = time.time() - start_time
            
            logger.info(f"{func.__name__} executed successfully", extra={
                "function": func.__name__,
                "execution_time": round(execution_time, 3),
                "success": True
            })
            
            return result
        
        except Exception as e:
            execution_time = time.time() - start_time
            logger.error(f"{func.__name__} failed after {execution_time:.3f}s", extra={
                "function": func.__name__, 
                "execution_time": round(execution_time, 3),
                "success": False,
                "error": str(e)
            })
            raise
    
    return wrapper


def async_measure_execution_time(func: Callable) -> Callable:
    """Decorator to measure async function execution time."""
    @functools.wraps(func)
    async def wrapper(*args, **kwargs) -> Any:
        start_time = time.time()
        try:
            result = await func(*args, **kwargs)
            execution_time = time.time() - start_time
            
            logger.info(f"{func.__name__} executed successfully", extra={
                "function": func.__name__,
                "execution_time": round(execution_time, 3),
                "success": True
            })
            
            return result
        
        except Exception as e:
            execution_time = time.time() - start_time
            logger.error(f"{func.__name__} failed after {execution_time:.3f}s", extra={
                "function": func.__name__,
                "execution_time": round(execution_time, 3), 
                "success": False,
                "error": str(e)
            })
            raise
    
    return wrapper


class PerformanceTracker:
    """Track performance metrics for the application."""
    
    def __init__(self):
        self.metrics: Dict[str, list] = {}
        self.logger = get_logger(__name__)
    
    def record_execution_time(self, operation: str, execution_time: float, success: bool = True):
        """Record execution time for an operation."""
        if operation not in self.metrics:
            self.metrics[operation] = []
        
        self.metrics[operation].append({
            "execution_time": execution_time,
            "success": success,
            "timestamp": time.time()
        })
    
    def get_statistics(self, operation: str = None) -> Dict[str, Any]:
        """Get performance statistics."""
        if operation:
            return self._get_operation_stats(operation)
        
        # Return stats for all operations
        stats = {}
        for op in self.metrics:
            stats[op] = self._get_operation_stats(op)
        
        return stats
    
    def _get_operation_stats(self, operation: str) -> Dict[str, Any]:
        """Get statistics for a specific operation."""
        if operation not in self.metrics or not self.metrics[operation]:
            return {
                "operation": operation,
                "total_calls": 0,
                "success_rate": 0,
                "avg_execution_time": 0,
                "min_execution_time": 0,
                "max_execution_time": 0
            }
        
        records = self.metrics[operation]
        execution_times = [r["execution_time"] for r in records]
        successful_calls = len([r for r in records if r["success"]])
        
        return {
            "operation": operation,
            "total_calls": len(records),
            "success_rate": round(successful_calls / len(records) * 100, 2),
            "avg_execution_time": round(sum(execution_times) / len(execution_times), 3),
            "min_execution_time": round(min(execution_times), 3),
            "max_execution_time": round(max(execution_times), 3)
        }
    
    def reset_metrics(self, operation: str = None):
        """Reset performance metrics."""
        if operation:
            self.metrics[operation] = []
        else:
            self.metrics.clear()


# Global performance tracker instance
performance_tracker = PerformanceTracker()