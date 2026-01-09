"""
Test fixtures and configuration.
"""

import pytest
import os


@pytest.fixture(autouse=True)
def reset_config():
    """Reset configuration before each test."""
    from taskflow.config import Config
    
    # Reset singleton
    Config._instance = None
    
    yield
    
    # Clean up after test
    Config._instance = None


@pytest.fixture
def memory_backend():
    """Provide a fresh memory backend."""
    from taskflow.queue import MemoryBackend
    return MemoryBackend()


@pytest.fixture
def task_queue(memory_backend):
    """Provide a task queue with memory backend."""
    from taskflow.queue import TaskQueue
    return TaskQueue(backend=memory_backend)


@pytest.fixture
def set_production_mode():
    """Set production environment for test."""
    os.environ["TASKFLOW_ENV"] = "production"
    yield
    os.environ.pop("TASKFLOW_ENV", None)


@pytest.fixture
def set_strict_mode():
    """Enable strict mode for test."""
    os.environ["TASKFLOW_STRICT"] = "true"
    yield
    os.environ.pop("TASKFLOW_STRICT", None)


# Note: Integration tests that require Redis or Postgres
# should be marked with appropriate pytest markers:
#
# @pytest.mark.integration
# @pytest.mark.redis
# def test_redis_backend():
#     ...
#
# Run with: pytest -m "not integration" for unit tests only
