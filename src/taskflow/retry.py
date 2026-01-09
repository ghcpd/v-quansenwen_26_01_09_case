"""
Retry policies and backoff strategies.
"""

import time
import random
from abc import ABC, abstractmethod
from typing import Optional

from .task import Task
from .config import Config, RETRY_BACKOFF_BASE, RETRY_BACKOFF_MAX


class RetryPolicy(ABC):
    """
    Abstract base class for retry policies.
    
    Retry policies determine whether a task should be retried
    and how long to wait before the retry.
    """
    
    @abstractmethod
    def should_retry(self, task: Task, error: Exception) -> bool:
        """
        Determine if a task should be retried.
        
        Args:
            task: The failed task
            error: The exception that caused failure
            
        Returns:
            True if the task should be retried.
        """
        pass
    
    @abstractmethod
    def get_delay(self, task: Task) -> float:
        """
        Get the delay before next retry.
        
        Args:
            task: The task being retried
            
        Returns:
            Delay in seconds.
        """
        pass


class ExponentialBackoff(RetryPolicy):
    """
    Exponential backoff retry policy.
    
    Delay doubles with each attempt, up to a maximum.
    Optionally adds jitter to prevent thundering herd.
    """
    
    def __init__(
        self,
        base: float = RETRY_BACKOFF_BASE,
        max_delay: float = RETRY_BACKOFF_MAX,
        jitter: bool = True,
    ):
        self.base = base
        self.max_delay = max_delay
        self.jitter = jitter
    
    def should_retry(self, task: Task, error: Exception) -> bool:
        """Check if task can be retried based on attempt count."""
        return task.can_retry()
    
    def get_delay(self, task: Task) -> float:
        """Calculate exponential backoff delay."""
        delay = self.base ** task.attempt
        delay = min(delay, self.max_delay)
        
        if self.jitter:
            # Add up to 25% jitter
            delay *= (1 + random.random() * 0.25)
        
        return delay


class LinearBackoff(RetryPolicy):
    """
    Linear backoff retry policy.
    
    Delay increases linearly with each attempt.
    """
    
    def __init__(self, increment: float = 60, max_delay: float = 3600):
        self.increment = increment
        self.max_delay = max_delay
    
    def should_retry(self, task: Task, error: Exception) -> bool:
        return task.can_retry()
    
    def get_delay(self, task: Task) -> float:
        delay = self.increment * task.attempt
        return min(delay, self.max_delay)


class NoRetry(RetryPolicy):
    """Policy that never retries."""
    
    def should_retry(self, task: Task, error: Exception) -> bool:
        return False
    
    def get_delay(self, task: Task) -> float:
        return 0


class ConditionalRetry(RetryPolicy):
    """
    Retry policy that only retries for specific error types.
    
    Useful for distinguishing transient errors from permanent failures.
    """
    
    # Errors that indicate transient failures
    TRANSIENT_ERRORS = (
        ConnectionError,
        TimeoutError,
        OSError,
    )
    
    def __init__(self, base_policy: RetryPolicy = None):
        self.base_policy = base_policy or ExponentialBackoff()
    
    def should_retry(self, task: Task, error: Exception) -> bool:
        """Only retry for transient errors."""
        if not isinstance(error, self.TRANSIENT_ERRORS):
            return False
        
        return self.base_policy.should_retry(task, error)
    
    def get_delay(self, task: Task) -> float:
        return self.base_policy.get_delay(task)


def get_default_policy() -> RetryPolicy:
    """
    Get the default retry policy based on configuration.
    
    Note: The config option for retry policy isn't actually implemented yet,
    so this always returns ExponentialBackoff for now.
    """
    # TODO: Add config option for retry policy
    return ExponentialBackoff()
