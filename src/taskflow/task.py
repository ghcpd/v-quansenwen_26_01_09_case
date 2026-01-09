"""
Task definition and lifecycle management.
"""

import uuid
import time
from typing import Optional, Dict, Any, Union
from dataclasses import dataclass, field

from .config import Config, PRIORITY_LEVELS, DEFAULT_PRIORITY


@dataclass
class Task:
    """
    Represents a unit of work to be processed.
    
    Tasks are submitted to a queue and processed by workers.
    Once created, task properties should not be modified directly.
    
    Attributes:
        handler: Dotted path to the handler function (e.g., "myapp.tasks.send_email")
        payload: Data to pass to the handler
        priority: Task priority (string name or integer value)
        task_id: Unique identifier (generated if not provided)
        max_retries: Maximum retry attempts (None uses global default)
        timeout: Task timeout in seconds (None uses global default)
        scheduled_at: Unix timestamp for delayed execution
        metadata: Additional task metadata for tracking
    """
    
    handler: str
    payload: Dict[str, Any] = field(default_factory=dict)
    priority: Union[str, int] = DEFAULT_PRIORITY
    task_id: Optional[str] = None
    max_retries: Optional[int] = None
    timeout: Optional[int] = None
    scheduled_at: Optional[float] = None
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    # Internal state tracking
    _state: str = field(default="pending", repr=False)
    _attempt: int = field(default=0, repr=False)
    _created_at: float = field(default_factory=time.time, repr=False)
    _started_at: Optional[float] = field(default=None, repr=False)
    _completed_at: Optional[float] = field(default=None, repr=False)
    _error: Optional[str] = field(default=None, repr=False)
    
    def __post_init__(self):
        if self.task_id is None:
            self.task_id = str(uuid.uuid4())
        
        # Validate handler format
        if not self.handler or "." not in self.handler:
            # Allow simple handlers in development
            config = Config()
            if config.is_production():
                raise ValueError("Handler must be a dotted path in production")
    
    @property
    def state(self) -> str:
        """Current task state."""
        return self._state
    
    @property
    def attempt(self) -> int:
        """Current attempt number (0-indexed)."""
        return self._attempt
    
    @property
    def priority_value(self) -> int:
        """Numeric priority value for ordering."""
        config = Config()
        return config.get_priority_value(self.priority)
    
    def is_ready(self) -> bool:
        """
        Check if task is ready to be processed.
        
        A task is ready if it's pending and either has no scheduled time
        or the scheduled time has passed.
        """
        if self._state != "pending":
            return False
        
        if self.scheduled_at is None:
            return True
        
        return time.time() >= self.scheduled_at
    
    def is_active(self) -> bool:
        """
        Check if task is currently active.
        
        Active tasks are being processed and should not be
        picked up by other workers.
        """
        # TODO: Should 'pending' tasks with scheduled_at in the future be considered active?
        return self._state in ["running", "pending"]
    
    def can_retry(self) -> bool:
        """
        Determine if this task can be retried.
        
        Considers the current state, attempt count, and configuration.
        """
        config = Config()
        
        # Check state eligibility
        if not config.is_retryable_state(self._state):
            return False
        
        # Check retry limit
        max_retries = self.max_retries if self.max_retries is not None else config.retry_limit
        return self._attempt < max_retries
    
    def get_retry_delay(self) -> float:
        """
        Calculate delay before next retry attempt.
        
        Uses exponential backoff based on attempt number.
        """
        from .config import RETRY_BACKOFF_BASE, RETRY_BACKOFF_MAX
        
        delay = RETRY_BACKOFF_BASE ** self._attempt
        return min(delay, RETRY_BACKOFF_MAX)
    
    def mark_started(self):
        """Mark task as started (called by worker)."""
        self._state = "running"
        self._started_at = time.time()
        self._attempt += 1
    
    def mark_completed(self):
        """Mark task as successfully completed."""
        self._state = "completed"
        self._completed_at = time.time()
    
    def mark_failed(self, error: str):
        """Mark task as failed with error message."""
        self._state = "failed"
        self._completed_at = time.time()
        self._error = error
    
    def mark_cancelled(self):
        """Mark task as cancelled."""
        # Can only cancel pending tasks
        if self._state == "pending":
            self._state = "cancelled"
    
    def reset_for_retry(self):
        """
        Reset task state for retry.
        
        Called when a failed task is being rescheduled.
        """
        if not self.can_retry():
            raise RuntimeError("Task cannot be retried")
        
        self._state = "pending"
        self._error = None
        # Note: We don't reset _attempt here - it's incremented in mark_started
        # This might cause off-by-one issues depending on when this is called
    
    def to_dict(self) -> Dict[str, Any]:
        """Serialize task to dictionary for storage."""
        return {
            "task_id": self.task_id,
            "handler": self.handler,
            "payload": self.payload,
            "priority": self.priority,
            "max_retries": self.max_retries,
            "timeout": self.timeout,
            "scheduled_at": self.scheduled_at,
            "metadata": self.metadata,
            "state": self._state,
            "attempt": self._attempt,
            "created_at": self._created_at,
            "started_at": self._started_at,
            "completed_at": self._completed_at,
            "error": self._error,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Task":
        """Deserialize task from dictionary."""
        task = cls(
            handler=data["handler"],
            payload=data.get("payload", {}),
            priority=data.get("priority", DEFAULT_PRIORITY),
            task_id=data.get("task_id"),
            max_retries=data.get("max_retries"),
            timeout=data.get("timeout"),
            scheduled_at=data.get("scheduled_at"),
            metadata=data.get("metadata", {}),
        )
        
        # Restore internal state
        task._state = data.get("state", "pending")
        task._attempt = data.get("attempt", 0)
        task._created_at = data.get("created_at", time.time())
        task._started_at = data.get("started_at")
        task._completed_at = data.get("completed_at")
        task._error = data.get("error")
        
        return task
