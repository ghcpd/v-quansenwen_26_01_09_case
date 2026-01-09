"""
Tests for Worker class.
"""

import pytest
import time
from unittest.mock import Mock, patch

from taskflow.worker import Worker, load_handler, HandlerNotFoundError
from taskflow.queue import TaskQueue, MemoryBackend
from taskflow.task import Task


def sample_handler(payload):
    """Sample handler for testing."""
    return payload.get("value", 0) * 2


def failing_handler(payload):
    """Handler that always fails."""
    raise ValueError("Intentional failure")


def slow_handler(payload):
    """Handler that takes a while."""
    import time
    time.sleep(payload.get("delay", 5))
    return "done"


class TestLoadHandler:
    """Tests for handler loading."""
    
    def test_load_valid_handler(self):
        """Test loading a valid handler."""
        handler = load_handler("tests.test_worker.sample_handler")
        
        result = handler({"value": 5})
        assert result == 10
    
    def test_load_invalid_module(self):
        """Test loading handler from nonexistent module."""
        with pytest.raises(HandlerNotFoundError):
            load_handler("nonexistent.module.handler")
    
    def test_load_invalid_function(self):
        """Test loading nonexistent function from valid module."""
        with pytest.raises(HandlerNotFoundError):
            load_handler("tests.test_worker.nonexistent_handler")


class TestWorker:
    """Tests for Worker class."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.backend = MemoryBackend()
        self.queue = TaskQueue(backend=self.backend)
    
    def test_worker_processes_task(self):
        """Test that worker processes a task."""
        task = Task(
            handler="tests.test_worker.sample_handler",
            payload={"value": 5},
        )
        self.queue.submit(task)
        
        worker = Worker(queue=self.queue, max_tasks=1)
        worker.start()
        
        # Task should be completed
        updated = self.queue.get_task(task.task_id)
        assert updated.state == "completed"
    
    def test_worker_handles_failure(self):
        """Test worker handling task failure."""
        task = Task(
            handler="tests.test_worker.failing_handler",
            payload={},
            max_retries=0,  # No retries
        )
        self.queue.submit(task)
        
        worker = Worker(queue=self.queue, max_tasks=1)
        worker.start()
        
        updated = self.queue.get_task(task.task_id)
        assert updated.state == "failed"
    
    @pytest.mark.skip(reason="Timeout behavior not fully specified")
    def test_worker_timeout(self):
        """Test task timeout handling."""
        # The timeout behavior and how it interacts with retries
        # needs clarification before this test can be written
        pass
    
    def test_worker_respects_max_tasks(self):
        """Test that worker stops after max_tasks."""
        for i in range(5):
            task = Task(
                handler="tests.test_worker.sample_handler",
                payload={"value": i},
            )
            self.queue.submit(task)
        
        worker = Worker(queue=self.queue, max_tasks=2)
        worker.start()
        
        assert worker._tasks_processed == 2


class TestWorkerRetry:
    """Tests for worker retry behavior."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.backend = MemoryBackend()
        self.queue = TaskQueue(backend=self.backend)
    
    # These tests are incomplete because the retry behavior
    # has some ambiguities that need clarification:
    # 1. When is attempt incremented?
    # 2. Does reset_for_retry affect the attempt count?
    # 3. How does scheduled_at work with retried tasks?
    
    @pytest.mark.skip(reason="Retry logic needs clarification")
    def test_retry_increments_attempt(self):
        """Test that retry increments attempt count correctly."""
        pass
    
    @pytest.mark.skip(reason="Retry logic needs clarification")  
    def test_retry_respects_limit(self):
        """Test that retries stop at limit."""
        pass
