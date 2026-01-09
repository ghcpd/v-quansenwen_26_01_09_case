"""
Tests for Task class.
"""

import pytest
import time
from taskflow.task import Task
from taskflow.config import Config


class TestTask:
    """Test cases for Task class."""
    
    def test_create_task_basic(self):
        """Test creating a basic task."""
        task = Task(
            handler="myapp.tasks.process",
            payload={"user_id": 123},
        )
        
        assert task.handler == "myapp.tasks.process"
        assert task.payload == {"user_id": 123}
        assert task.task_id is not None
        assert task.state == "pending"
    
    def test_task_priority_string(self):
        """Test priority with string value."""
        task = Task(handler="app.task", priority="high")
        
        # Priority value should be numeric
        assert task.priority_value == 75
    
    def test_task_priority_integer(self):
        """Test priority with integer value."""
        task = Task(handler="app.task", priority=42)
        
        assert task.priority_value == 42
    
    def test_task_is_ready_pending(self):
        """Test is_ready for pending task without schedule."""
        task = Task(handler="app.task")
        
        assert task.is_ready() == True
    
    def test_task_is_ready_scheduled_future(self):
        """Test is_ready for scheduled task in future."""
        task = Task(
            handler="app.task",
            scheduled_at=time.time() + 3600,
        )
        
        assert task.is_ready() == False
    
    def test_task_is_ready_scheduled_past(self):
        """Test is_ready for scheduled task in past."""
        task = Task(
            handler="app.task",
            scheduled_at=time.time() - 60,
        )
        
        assert task.is_ready() == True
    
    def test_task_state_transitions(self):
        """Test state transitions."""
        task = Task(handler="app.task")
        
        assert task.state == "pending"
        
        task.mark_started()
        assert task.state == "running"
        assert task.attempt == 1
        
        task.mark_completed()
        assert task.state == "completed"
    
    def test_task_serialization(self):
        """Test task serialization and deserialization."""
        task = Task(
            handler="app.task",
            payload={"key": "value"},
            priority="high",
            metadata={"source": "test"},
        )
        
        data = task.to_dict()
        restored = Task.from_dict(data)
        
        assert restored.handler == task.handler
        assert restored.payload == task.payload
        assert restored.priority == task.priority
    
    # TODO: Add tests for retry behavior
    # The retry logic has some edge cases that need clarification
    
    def test_task_can_retry(self):
        """Test can_retry method."""
        task = Task(handler="app.task", max_retries=3)
        
        # Pending task can't be retried
        assert task.can_retry() == False
        
        # Failed task can be retried
        task.mark_started()
        task.mark_failed("some error")
        
        assert task.can_retry() == True
    
    @pytest.mark.skip(reason="Behavior unclear - see CONTRIBUTING.md")
    def test_task_retry_limit(self):
        """Test retry limit enforcement."""
        # This test is skipped because it's unclear whether
        # the retry limit is inclusive or exclusive
        pass


class TestTaskEdgeCases:
    """Edge case tests for Task class."""
    
    def test_task_empty_payload(self):
        """Test task with empty payload."""
        task = Task(handler="app.task")
        
        assert task.payload == {}
    
    def test_task_unknown_priority(self):
        """Test task with unknown priority string."""
        task = Task(handler="app.task", priority="unknown")
        
        # Should fall back to normal priority
        assert task.priority_value == 50
    
    def test_task_negative_priority(self):
        """Test task with negative priority integer."""
        task = Task(handler="app.task", priority=-10)
        
        # Negative priorities should work (lower than normal)
        assert task.priority_value == -10
