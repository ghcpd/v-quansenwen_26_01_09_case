"""
Utility functions and helpers.
"""

import hashlib
import time
from typing import Any, Dict, Optional


def generate_task_id(handler: str, payload: Dict[str, Any], unique: bool = True) -> str:
    """
    Generate a task ID.
    
    Args:
        handler: Task handler path
        payload: Task payload
        unique: If True, includes timestamp for uniqueness.
                If False, same handler+payload always gives same ID.
                
    Returns:
        Generated task ID.
    """
    import json
    
    data = f"{handler}:{json.dumps(payload, sort_keys=True)}"
    
    if unique:
        data += f":{time.time()}"
    
    return hashlib.sha256(data.encode()).hexdigest()[:16]


def parse_handler_path(handler: str) -> tuple:
    """
    Parse a handler path into module and function.
    
    Args:
        handler: Dotted path like "myapp.tasks.process"
        
    Returns:
        Tuple of (module_path, function_name)
        
    Raises:
        ValueError: If handler format is invalid.
    """
    if "." not in handler:
        raise ValueError(f"Invalid handler format: {handler}")
    
    return handler.rsplit(".", 1)


def format_duration(seconds: float) -> str:
    """Format a duration in seconds to human-readable string."""
    if seconds < 60:
        return f"{seconds:.1f}s"
    elif seconds < 3600:
        return f"{seconds / 60:.1f}m"
    else:
        return f"{seconds / 3600:.1f}h"


def is_valid_priority(priority: Any) -> bool:
    """
    Check if a priority value is valid.
    
    Valid priorities are:
    - String names: "critical", "high", "normal", "low"
    - Integers: Any integer value (higher = more priority)
    
    Note: This doesn't validate that string priorities are known values.
    Unknown strings default to "normal" in the config.
    """
    return isinstance(priority, (str, int))


class RateLimiter:
    """
    Simple rate limiter for controlling task submission.
    
    Uses token bucket algorithm.
    """
    
    def __init__(self, rate: float, burst: int = 1):
        """
        Args:
            rate: Tasks per second
            burst: Maximum burst size
        """
        self.rate = rate
        self.burst = burst
        self._tokens = burst
        self._last_update = time.time()
    
    def acquire(self, timeout: float = None) -> bool:
        """
        Acquire a token, blocking if necessary.
        
        Args:
            timeout: Maximum time to wait. None = no timeout.
            
        Returns:
            True if token acquired, False if timed out.
        """
        start = time.time()
        
        while True:
            self._refill()
            
            if self._tokens >= 1:
                self._tokens -= 1
                return True
            
            if timeout is not None and time.time() - start >= timeout:
                return False
            
            # Wait for next token
            time.sleep(1 / self.rate)
    
    def _refill(self):
        """Refill tokens based on elapsed time."""
        now = time.time()
        elapsed = now - self._last_update
        self._tokens = min(self.burst, self._tokens + elapsed * self.rate)
        self._last_update = now


class TaskDeduplicator:
    """
    Prevents duplicate task submissions.
    
    Uses handler + payload hash to identify duplicates.
    Note: Only works within a single process - doesn't share state.
    """
    
    def __init__(self, ttl: float = 300):
        """
        Args:
            ttl: How long to remember tasks (seconds)
        """
        self.ttl = ttl
        self._seen: Dict[str, float] = {}
    
    def is_duplicate(self, handler: str, payload: Dict[str, Any]) -> bool:
        """Check if this task was recently submitted."""
        self._cleanup()
        
        key = generate_task_id(handler, payload, unique=False)
        return key in self._seen
    
    def mark_seen(self, handler: str, payload: Dict[str, Any]):
        """Mark a task as submitted."""
        key = generate_task_id(handler, payload, unique=False)
        self._seen[key] = time.time()
    
    def _cleanup(self):
        """Remove expired entries."""
        cutoff = time.time() - self.ttl
        self._seen = {k: v for k, v in self._seen.items() if v > cutoff}
