"""
Tests for TaskQueue class.
"""

import pytest
from taskflow.queue import TaskQueue, MemoryBackend
from taskflow.task import Task


class TestTaskQueue:
    """Test cases for TaskQueue."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.backend = MemoryBackend()
        self.queue = TaskQueue(backend=self.backend)
    
    def test_submit_task(self):
        """Test submitting a task."""
        task = Task(handler="app.task", payload={"x": 1})
        
        task_id = self.queue.submit(task)
        
        assert task_id is not None
        assert self.queue.get_task(task_id) is not None
    
    def test_get_status(self):
        """Test getting task status."""
        task = Task(handler="app.task")
        task_id = self.queue.submit(task)
        
        status = self.queue.get_status(task_id)
        
        assert status == "pending"
    
    def test_cancel_pending_task(self):
        """Test cancelling a pending task."""
        task = Task(handler="app.task")
        task_id = self.queue.submit(task)
        
        result = self.queue.cancel(task_id)
        
        assert result == True
        assert self.queue.get_status(task_id) == "cancelled"
    
    def test_cancel_nonexistent_task(self):
        """Test cancelling a task that doesn't exist."""
        result = self.queue.cancel("nonexistent-id")
        
        assert result == False
    
    def test_list_pending(self):
        """Test listing pending tasks."""
        for i in range(5):
            task = Task(handler=f"app.task{i}")
            self.queue.submit(task)
        
        pending = self.queue.list_pending()
        
        assert len(pending) == 5
    
    def test_queue_depth(self):
        """Test queue depth calculation."""
        for i in range(3):
            self.queue.submit(Task(handler="app.task"))
        
        depth = self.queue.get_queue_depth()
        
        assert depth == 3


class TestMemoryBackend:
    """Tests for MemoryBackend."""
    
    def test_pop_order_by_priority(self):
        """Test that pop returns highest priority task first."""
        backend = MemoryBackend()
        
        low = Task(handler="app.low", priority="low")
        high = Task(handler="app.high", priority="high")
        normal = Task(handler="app.normal", priority="normal")
        
        backend.push(low)
        backend.push(normal)
        backend.push(high)
        
        first = backend.pop("worker-1")
        
        assert first.handler == "app.high"
    
    def test_pop_fifo_same_priority(self):
        """Test that tasks with same priority are FIFO."""
        backend = MemoryBackend()
        
        task1 = Task(handler="app.first", priority="normal")
        task2 = Task(handler="app.second", priority="normal")
        
        backend.push(task1)
        backend.push(task2)
        
        first = backend.pop("worker-1")
        
        # Should be FIFO within same priority
        # But is this guaranteed? The docs say "generally FIFO"...
        assert first.handler == "app.first"
    
    def test_pop_empty_queue(self):
        """Test popping from empty queue."""
        backend = MemoryBackend()
        
        result = backend.pop("worker-1")
        
        assert result is None
    
    @pytest.mark.skip(reason="Need to clarify expected behavior")
    def test_pop_concurrent_workers(self):
        """Test concurrent pops don't return same task."""
        # This test requires threading and the expected behavior
        # under contention is not fully specified
        pass


# Note: Redis backend tests are in a separate file
# They require a running Redis instance
