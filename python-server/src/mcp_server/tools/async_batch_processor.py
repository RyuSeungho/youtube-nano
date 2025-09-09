"""
Async batch processor for handling multiple video/image generation requests efficiently.
"""
import asyncio
import time
from typing import Dict, Any, List, Optional, Callable, Awaitable
from dataclasses import dataclass
from enum import Enum
from src.utils.logger import get_logger


class TaskStatus(Enum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress" 
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


@dataclass
class BatchTask:
    """Individual task in a batch."""
    id: str
    task_type: str
    params: Dict[str, Any]
    status: TaskStatus = TaskStatus.PENDING
    result: Optional[Dict[str, Any]] = None
    error: Optional[str] = None
    created_at: float = 0.0
    started_at: Optional[float] = None
    completed_at: Optional[float] = None
    dependencies: List[str] = None  # Task IDs this task depends on
    
    def __post_init__(self):
        if self.created_at == 0.0:
            self.created_at = time.time()
        if self.dependencies is None:
            self.dependencies = []
    
    @property
    def duration(self) -> Optional[float]:
        """Get task duration if completed."""
        if self.started_at and self.completed_at:
            return self.completed_at - self.started_at
        return None
    
    @property
    def is_ready(self) -> bool:
        """Check if task is ready to be executed (all dependencies met)."""
        return self.status == TaskStatus.PENDING


class AsyncBatchProcessor:
    """Async batch processor for handling multiple generation tasks efficiently."""
    
    def __init__(self, max_concurrent_tasks: int = 3, task_timeout: int = 300):
        self.max_concurrent_tasks = max_concurrent_tasks
        self.task_timeout = task_timeout
        self.logger = get_logger(__name__)
        
        # Task management
        self._tasks: Dict[str, BatchTask] = {}
        self._task_handlers: Dict[str, Callable[[Dict[str, Any]], Awaitable[Dict[str, Any]]]] = {}
        self._running_tasks: Dict[str, asyncio.Task] = {}
        
        # Semaphore for concurrent task limiting
        self._semaphore = asyncio.Semaphore(max_concurrent_tasks)
        
        # Batch execution stats
        self.stats = {
            "total_tasks": 0,
            "completed_tasks": 0,
            "failed_tasks": 0,
            "cancelled_tasks": 0,
            "total_duration": 0.0,
            "avg_duration": 0.0
        }
    
    def register_handler(self, task_type: str, handler: Callable[[Dict[str, Any]], Awaitable[Dict[str, Any]]]):
        """Register a handler function for a specific task type."""
        self._task_handlers[task_type] = handler
        self.logger.debug(f"Registered handler for task type: {task_type}")
    
    def add_task(self, task_id: str, task_type: str, params: Dict[str, Any], dependencies: List[str] = None) -> BatchTask:
        """Add a task to the batch."""
        if task_id in self._tasks:
            raise ValueError(f"Task with ID {task_id} already exists")
        
        if task_type not in self._task_handlers:
            raise ValueError(f"No handler registered for task type: {task_type}")
        
        task = BatchTask(
            id=task_id,
            task_type=task_type,
            params=params,
            dependencies=dependencies or []
        )
        
        self._tasks[task_id] = task
        self.stats["total_tasks"] += 1
        
        self.logger.info(f"Added task {task_id} of type {task_type}", extra={
            "task_id": task_id,
            "task_type": task_type,
            "dependencies": dependencies
        })
        
        return task
    
    async def execute_batch(self) -> Dict[str, Dict[str, Any]]:
        """Execute all tasks in the batch with dependency resolution."""
        self.logger.info(f"Starting batch execution with {len(self._tasks)} tasks")
        start_time = time.time()
        
        try:
            # Create task execution coroutines
            execution_tasks = []
            
            # Process tasks in dependency order
            while self._has_pending_tasks():
                ready_tasks = self._get_ready_tasks()
                
                if not ready_tasks and self._has_pending_tasks():
                    # Circular dependency or missing dependency
                    pending_tasks = [t.id for t in self._tasks.values() if t.status == TaskStatus.PENDING]
                    self.logger.error(f"Circular dependency detected or missing dependencies for tasks: {pending_tasks}")
                    break
                
                # Start ready tasks (respecting concurrency limit)
                for task in ready_tasks:
                    execution_task = asyncio.create_task(self._execute_task(task))
                    execution_tasks.append(execution_task)
                    self._running_tasks[task.id] = execution_task
                
                # Wait for at least one task to complete before continuing
                if execution_tasks:
                    done, pending = await asyncio.wait(execution_tasks, return_when=asyncio.FIRST_COMPLETED)
                    
                    # Process completed tasks
                    for completed_task in done:
                        execution_tasks.remove(completed_task)
                        # Find and remove from running tasks
                        task_id_to_remove = None
                        for task_id, running_task in self._running_tasks.items():
                            if running_task == completed_task:
                                task_id_to_remove = task_id
                                break
                        if task_id_to_remove:
                            del self._running_tasks[task_id_to_remove]
            
            # Wait for all remaining tasks to complete
            if execution_tasks:
                await asyncio.gather(*execution_tasks, return_exceptions=True)
            
            execution_time = time.time() - start_time
            self.stats["total_duration"] = execution_time
            
            # Calculate average duration
            completed_count = sum(1 for t in self._tasks.values() if t.status == TaskStatus.COMPLETED)
            if completed_count > 0:
                total_task_duration = sum(t.duration for t in self._tasks.values() if t.duration)
                self.stats["avg_duration"] = total_task_duration / completed_count
            
            self.logger.info(f"Batch execution completed", extra={
                "total_tasks": len(self._tasks),
                "completed": self.stats["completed_tasks"],
                "failed": self.stats["failed_tasks"],
                "execution_time": round(execution_time, 2)
            })
            
            # Return results
            return {task_id: {
                "status": task.status.value,
                "result": task.result,
                "error": task.error,
                "duration": task.duration
            } for task_id, task in self._tasks.items()}
        
        except Exception as e:
            self.logger.error(f"Batch execution failed: {str(e)}", exc_info=True)
            raise
    
    async def _execute_task(self, task: BatchTask) -> None:
        """Execute a single task."""
        async with self._semaphore:  # Limit concurrent executions
            task.status = TaskStatus.IN_PROGRESS
            task.started_at = time.time()
            
            try:
                self.logger.info(f"Executing task {task.id}", extra={
                    "task_id": task.id,
                    "task_type": task.task_type
                })
                
                # Execute task with timeout
                handler = self._task_handlers[task.task_type]
                task.result = await asyncio.wait_for(handler(task.params), timeout=self.task_timeout)
                
                task.status = TaskStatus.COMPLETED
                task.completed_at = time.time()
                self.stats["completed_tasks"] += 1
                
                self.logger.info(f"Task {task.id} completed successfully", extra={
                    "task_id": task.id,
                    "duration": task.duration
                })
                
            except asyncio.TimeoutError:
                task.status = TaskStatus.FAILED
                task.error = f"Task timed out after {self.task_timeout} seconds"
                task.completed_at = time.time()
                self.stats["failed_tasks"] += 1
                
                self.logger.error(f"Task {task.id} timed out", extra={
                    "task_id": task.id,
                    "timeout": self.task_timeout
                })
                
            except Exception as e:
                task.status = TaskStatus.FAILED
                task.error = str(e)
                task.completed_at = time.time()
                self.stats["failed_tasks"] += 1
                
                self.logger.error(f"Task {task.id} failed: {str(e)}", extra={
                    "task_id": task.id,
                    "error": str(e)
                }, exc_info=True)
    
    def _has_pending_tasks(self) -> bool:
        """Check if there are any pending tasks."""
        return any(task.status == TaskStatus.PENDING for task in self._tasks.values())
    
    def _get_ready_tasks(self) -> List[BatchTask]:
        """Get tasks that are ready to be executed (all dependencies satisfied)."""
        ready_tasks = []
        
        for task in self._tasks.values():
            if task.status != TaskStatus.PENDING:
                continue
            
            # Check if all dependencies are completed
            dependencies_met = all(
                self._tasks.get(dep_id, {}).status == TaskStatus.COMPLETED 
                for dep_id in task.dependencies
            )
            
            if dependencies_met:
                ready_tasks.append(task)
        
        return ready_tasks
    
    def get_task_status(self, task_id: str) -> Optional[Dict[str, Any]]:
        """Get status of a specific task."""
        task = self._tasks.get(task_id)
        if not task:
            return None
        
        return {
            "id": task.id,
            "type": task.task_type,
            "status": task.status.value,
            "result": task.result,
            "error": task.error,
            "duration": task.duration,
            "created_at": task.created_at,
            "started_at": task.started_at,
            "completed_at": task.completed_at
        }
    
    def get_batch_status(self) -> Dict[str, Any]:
        """Get overall batch status and statistics."""
        return {
            "total_tasks": len(self._tasks),
            "pending": len([t for t in self._tasks.values() if t.status == TaskStatus.PENDING]),
            "in_progress": len([t for t in self._tasks.values() if t.status == TaskStatus.IN_PROGRESS]),
            "completed": len([t for t in self._tasks.values() if t.status == TaskStatus.COMPLETED]),
            "failed": len([t for t in self._tasks.values() if t.status == TaskStatus.FAILED]),
            "stats": self.stats
        }
    
    async def cancel_task(self, task_id: str) -> bool:
        """Cancel a specific task."""
        task = self._tasks.get(task_id)
        if not task:
            return False
        
        if task.status == TaskStatus.IN_PROGRESS:
            # Cancel running task
            running_task = self._running_tasks.get(task_id)
            if running_task:
                running_task.cancel()
                del self._running_tasks[task_id]
        
        task.status = TaskStatus.CANCELLED
        task.completed_at = time.time()
        self.stats["cancelled_tasks"] += 1
        
        self.logger.info(f"Task {task_id} cancelled")
        return True
    
    async def cancel_all(self) -> int:
        """Cancel all pending and running tasks."""
        cancelled_count = 0
        
        for task_id in list(self._tasks.keys()):
            if await self.cancel_task(task_id):
                cancelled_count += 1
        
        return cancelled_count
    
    def clear(self) -> None:
        """Clear all tasks and reset statistics."""
        self._tasks.clear()
        self._running_tasks.clear()
        self.stats = {
            "total_tasks": 0,
            "completed_tasks": 0,
            "failed_tasks": 0,
            "cancelled_tasks": 0,
            "total_duration": 0.0,
            "avg_duration": 0.0
        }
        self.logger.info("Batch processor cleared")