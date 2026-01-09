"""
Task queue interface and implementation.
"""

import threading
from typing import Optional, List, Dict, Any, Callable
from abc import ABC, abstractmethod

from .task import Task
from .config import Config


class Backend(ABC):
    """
    Abstract base class for storage backends.
    
    Backends are responsible for persisting tasks and providing
    atomic operations for queue management.
    """
    
    @abstractmethod
    def push(self, task: Task) -> str:
        """Add a task to the queue. Returns task ID."""
        pass
    
    @abstractmethod
    def pop(self, worker_id: str) -> Optional[Task]:
        """
        Atomically retrieve and claim the next available task.
        
        Returns None if no tasks are available.
        The returned task should be marked as running.
        """
        pass
    
    @abstractmethod
    def get(self, task_id: str) -> Optional[Task]:
        """Retrieve a task by ID."""
        pass
    
    @abstractmethod
    def update(self, task: Task) -> bool:
        """Update task state. Returns True if successful."""
        pass
    
    @abstractmethod
    def delete(self, task_id: str) -> bool:
        """Remove a task from the queue."""
        pass
    
    @abstractmethod
    def list_tasks(self, state: Optional[str] = None, limit: int = 100) -> List[Task]:
        """List tasks, optionally filtered by state."""
        pass
    
    def get_pending_count(self) -> int:
        """Get count of pending tasks."""
        return len(self.list_tasks(state="pending", limit=10000))
    
    def cleanup_old_tasks(self, max_age_seconds: int = 86400) -> int:
        """
        Remove completed/failed tasks older than max_age.
        
        Returns count of removed tasks.
        """
        # Default implementation - backends can override for efficiency
        import time
        cutoff = time.time() - max_age_seconds
        removed = 0
        
        for task in self.list_tasks(limit=10000):
            if task.state in ["completed", "failed", "cancelled"]:
                if task._completed_at and task._completed_at < cutoff:
                    if self.delete(task.task_id):
                        removed += 1
        
        return removed


class MemoryBackend(Backend):
    """
    In-memory backend for development and testing.
    
    Not suitable for production use - data is lost on restart.
    """
    
    def __init__(self):
        self._tasks: Dict[str, Task] = {}
        self._lock = threading.Lock()
    
    def push(self, task: Task) -> str:
        with self._lock:
            self._tasks[task.task_id] = task
        return task.task_id
    
    def pop(self, worker_id: str) -> Optional[Task]:
        with self._lock:
            # Find highest priority ready task
            ready_tasks = [t for t in self._tasks.values() if t.is_ready()]
            
            if not ready_tasks:
                return None
            
            # Sort by priority (higher first), then by creation time
            ready_tasks.sort(key=lambda t: (-t.priority_value, t._created_at))
            
            task = ready_tasks[0]
            task.mark_started()
            
            # Store worker association in metadata
            task.metadata["_worker"] = worker_id
            
            return task
    
    def get(self, task_id: str) -> Optional[Task]:
        return self._tasks.get(task_id)
    
    def update(self, task: Task) -> bool:
        if task.task_id not in self._tasks:
            return False
        
        with self._lock:
            self._tasks[task.task_id] = task
        return True
    
    def delete(self, task_id: str) -> bool:
        with self._lock:
            if task_id in self._tasks:
                del self._tasks[task_id]
                return True
        return False
    
    def list_tasks(self, state: Optional[str] = None, limit: int = 100) -> List[Task]:
        with self._lock:
            tasks = list(self._tasks.values())
            
            if state:
                tasks = [t for t in tasks if t.state == state]
            
            return tasks[:limit]


class RedisBackend(Backend):
    """
    Redis-based backend for production use.
    
    Provides persistence and supports multiple workers.
    """
    
    def __init__(self, url: str = None):
        import redis
        
        config = Config()
        self.url = url or config.redis_url
        self.client = redis.from_url(self.url)
        
        # Key prefixes
        self.task_key = "taskflow:task:"
        self.queue_key = "taskflow:queue"
        self.priority_queues = "taskflow:priority:"
    
    def push(self, task: Task) -> str:
        import json
        
        # Store task data
        self.client.set(
            self.task_key + task.task_id,
            json.dumps(task.to_dict())
        )
        
        # Add to priority queue
        # We use negative priority for ZSET ordering (higher priority = lower score)
        score = -task.priority_value
        if task.scheduled_at:
            # Scheduled tasks use scheduled_at as secondary sort
            score = task.scheduled_at
        
        self.client.zadd(self.queue_key, {task.task_id: score})
        
        return task.task_id
    
    def pop(self, worker_id: str) -> Optional[Task]:
        import json
        import time
        
        # Get highest priority task
        # Note: This is not fully atomic - there's a race condition here
        result = self.client.zrange(self.queue_key, 0, 0)
        
        if not result:
            return None
        
        task_id = result[0].decode() if isinstance(result[0], bytes) else result[0]
        
        # Remove from queue
        removed = self.client.zrem(self.queue_key, task_id)
        if not removed:
            # Someone else got it
            return None
        
        # Get and update task
        data = self.client.get(self.task_key + task_id)
        if not data:
            return None
        
        task = Task.from_dict(json.loads(data))
        
        # Check if task is ready (for scheduled tasks)
        if not task.is_ready():
            # Put it back
            self.push(task)
            return None
        
        task.mark_started()
        task.metadata["_worker"] = worker_id
        self.update(task)
        
        return task
    
    def get(self, task_id: str) -> Optional[Task]:
        import json
        
        data = self.client.get(self.task_key + task_id)
        if not data:
            return None
        
        return Task.from_dict(json.loads(data))
    
    def update(self, task: Task) -> bool:
        import json
        
        key = self.task_key + task.task_id
        if not self.client.exists(key):
            return False
        
        self.client.set(key, json.dumps(task.to_dict()))
        return True
    
    def delete(self, task_id: str) -> bool:
        key = self.task_key + task_id
        self.client.zrem(self.queue_key, task_id)
        return bool(self.client.delete(key))
    
    def list_tasks(self, state: Optional[str] = None, limit: int = 100) -> List[Task]:
        import json
        
        # This is inefficient - in production you'd want a secondary index
        pattern = self.task_key + "*"
        tasks = []
        
        for key in self.client.scan_iter(pattern, count=limit * 2):
            data = self.client.get(key)
            if data:
                task = Task.from_dict(json.loads(data))
                if state is None or task.state == state:
                    tasks.append(task)
                    if len(tasks) >= limit:
                        break
        
        return tasks


def get_backend(backend_type: str = None) -> Backend:
    """
    Factory function to get the appropriate backend.
    
    Uses configuration if backend_type is not specified.
    """
    config = Config()
    backend_type = backend_type or config.backend
    
    if backend_type == "memory":
        return MemoryBackend()
    elif backend_type == "redis":
        return RedisBackend()
    elif backend_type == "postgres":
        # TODO: PostgreSQL backend not yet implemented
        raise NotImplementedError("PostgreSQL backend coming soon")
    else:
        raise ValueError(f"Unknown backend type: {backend_type}")


class TaskQueue:
    """
    Main interface for submitting and managing tasks.
    
    Example:
        queue = TaskQueue()
        task_id = queue.submit(Task(handler="myapp.process", payload={"x": 1}))
        status = queue.get_status(task_id)
    """
    
    def __init__(self, backend: Backend = None):
        """
        Initialize the task queue.
        
        Args:
            backend: Storage backend to use. If None, uses configured default.
        """
        self._backend = backend or get_backend()
        self._hooks: Dict[str, List[Callable]] = {
            "before_submit": [],
            "after_submit": [],
            "before_complete": [],
            "after_complete": [],
        }
    
    def submit(self, task: Task) -> str:
        """
        Submit a task for processing.
        
        Returns:
            Task ID that can be used to track the task.
            
        Raises:
            ValueError: If task validation fails.
        """
        self._run_hooks("before_submit", task)
        
        # Validate task
        self._validate_task(task)
        
        task_id = self._backend.push(task)
        
        self._run_hooks("after_submit", task)
        
        return task_id
    
    def submit_batch(self, tasks: List[Task]) -> List[str]:
        """
        Submit multiple tasks at once.
        
        More efficient than calling submit() in a loop for some backends.
        """
        # Currently just loops - backends can override for batch operations
        return [self.submit(task) for task in tasks]
    
    def get_task(self, task_id: str) -> Optional[Task]:
        """Retrieve a task by ID."""
        return self._backend.get(task_id)
    
    def get_status(self, task_id: str) -> Optional[str]:
        """Get the current status of a task."""
        task = self._backend.get(task_id)
        return task.state if task else None
    
    def cancel(self, task_id: str) -> bool:
        """
        Cancel a pending task.
        
        Returns True if task was cancelled, False if task couldn't be cancelled
        (e.g., already running or completed).
        """
        task = self._backend.get(task_id)
        if not task:
            return False
        
        if task.state != "pending":
            # Can't cancel non-pending tasks
            # Or can we? Some systems allow cancelling running tasks...
            return False
        
        task.mark_cancelled()
        return self._backend.update(task)
    
    def retry(self, task_id: str) -> bool:
        """
        Manually retry a failed task.
        
        Bypasses the automatic retry logic and retry limits.
        """
        task = self._backend.get(task_id)
        if not task:
            return False
        
        if task.state not in ["failed", "cancelled"]:
            return False
        
        # Reset state for retry
        task._state = "pending"
        task._error = None
        # Should we reset attempt count? Unclear from spec...
        
        return self._backend.update(task)
    
    def list_pending(self, limit: int = 100) -> List[Task]:
        """List pending tasks."""
        return self._backend.list_tasks(state="pending", limit=limit)
    
    def list_failed(self, limit: int = 100) -> List[Task]:
        """List failed tasks."""
        return self._backend.list_tasks(state="failed", limit=limit)
    
    def get_queue_depth(self) -> int:
        """Get number of pending tasks."""
        return self._backend.get_pending_count()
    
    def register_hook(self, event: str, callback: Callable):
        """Register a callback for queue events."""
        if event in self._hooks:
            self._hooks[event].append(callback)
    
    def _run_hooks(self, event: str, *args):
        """Run registered hooks for an event."""
        for hook in self._hooks.get(event, []):
            try:
                hook(*args)
            except Exception:
                # Don't let hook errors break the queue
                pass
    
    def _validate_task(self, task: Task):
        """
        Validate task before submission.
        
        In strict mode, performs additional validation.
        """
        config = Config()
        
        if not task.handler:
            raise ValueError("Task handler is required")
        
        if config.enable_strict_mode:
            # Additional validation in strict mode
            if not isinstance(task.priority, (str, int)):
                raise ValueError("Priority must be string or int")
            
            # Verify handler path format
            parts = task.handler.split(".")
            if len(parts) < 2:
                raise ValueError("Handler must be a dotted module path")
