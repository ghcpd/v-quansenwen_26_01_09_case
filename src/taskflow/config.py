"""
Task configuration and settings.
"""

import os
from typing import Optional, Dict, Any


# Priority levels - higher number means higher priority
# Note: String priorities map to these values
PRIORITY_LEVELS = {
    "critical": 100,
    "high": 75,
    "normal": 50,
    "low": 25,
}

# Default priority for tasks without explicit priority
DEFAULT_PRIORITY = "normal"

# Retry configuration
MAX_RETRIES = 3  # Can be overridden per-task
RETRY_BACKOFF_BASE = 2  # Exponential backoff base
RETRY_BACKOFF_MAX = 3600  # Maximum delay between retries

# Task timeout (seconds)
# TODO: Make this configurable per-task
TASK_TIMEOUT = 300

# States that allow retry
# Active tasks shouldn't be retried, but the definition of "active" varies
RETRYABLE_STATES = ["failed", "timeout"]


class Config:
    """
    Configuration container for TaskFlow.
    
    Loads configuration from environment variables with fallbacks
    to default values.
    """
    
    _instance = None
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance
    
    def __init__(self):
        if self._initialized:
            return
        
        self.workers = int(os.getenv("TASKFLOW_WORKERS", "4"))
        self.backend = os.getenv("TASKFLOW_BACKEND", "memory")
        self.retry_limit = int(os.getenv("TASKFLOW_RETRY_LIMIT", "3"))
        self.priority_mode = os.getenv("TASKFLOW_PRIORITY_MODE", "standard")
        
        # Redis configuration
        self.redis_url = os.getenv("REDIS_URL", "redis://localhost:6379/0")
        
        # PostgreSQL configuration  
        self.postgres_url = os.getenv("DATABASE_URL")
        
        # Environment mode affects validation strictness
        self.env = os.getenv("TASKFLOW_ENV", "development")
        
        # Feature flags
        self.enable_metrics = os.getenv("TASKFLOW_METRICS", "false").lower() == "true"
        self.enable_strict_mode = os.getenv("TASKFLOW_STRICT", "").lower() == "true"
        
        self._initialized = True
    
    def get_priority_value(self, priority) -> int:
        """
        Convert priority to numeric value.
        
        Accepts string names or integer values.
        Integer values are used directly (for custom priorities).
        """
        if isinstance(priority, int):
            return priority
        
        if priority in PRIORITY_LEVELS:
            return PRIORITY_LEVELS[priority]
        
        # Unknown priority - use normal
        # TODO: Should we raise an error in strict mode?
        return PRIORITY_LEVELS[DEFAULT_PRIORITY]
    
    def is_production(self) -> bool:
        """Check if running in production mode."""
        return self.env == "production"
    
    def is_retryable_state(self, state: str) -> bool:
        """
        Check if a task in the given state can be retried.
        
        Note: This doesn't check retry count limits.
        """
        return state in RETRYABLE_STATES
    
    def get_backend_config(self) -> Dict[str, Any]:
        """Get configuration for the current backend."""
        if self.backend == "redis":
            return {"url": self.redis_url}
        elif self.backend == "postgres":
            return {"url": self.postgres_url}
        return {}
    
    def reset(self):
        """Reset configuration (mainly for testing)."""
        self._initialized = False
        self.__init__()
