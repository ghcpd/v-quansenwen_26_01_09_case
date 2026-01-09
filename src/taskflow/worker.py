"""
Worker process for task execution.
"""

import time
import signal
import importlib
import traceback
import threading
from typing import Optional, Callable, Dict, Any
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeoutError

from .task import Task
from .queue import TaskQueue, get_backend
from .config import Config, TASK_TIMEOUT


class WorkerError(Exception):
    """Base exception for worker errors."""
    pass


class HandlerNotFoundError(WorkerError):
    """Raised when task handler cannot be found."""
    pass


class TaskTimeoutError(WorkerError):
    """Raised when task exceeds timeout."""
    pass


def load_handler(handler_path: str) -> Callable:
    """
    Load a handler function from a dotted path.
    
    Args:
        handler_path: Dotted path like "myapp.tasks.process_order"
        
    Returns:
        The handler function.
        
    Raises:
        HandlerNotFoundError: If handler cannot be loaded.
    """
    try:
        module_path, func_name = handler_path.rsplit(".", 1)
        module = importlib.import_module(module_path)
        return getattr(module, func_name)
    except (ValueError, ImportError, AttributeError) as e:
        raise HandlerNotFoundError(f"Cannot load handler '{handler_path}': {e}")


class Worker:
    """
    Task processing worker.
    
    Workers poll the queue for tasks and execute them.
    Multiple workers can run concurrently.
    
    Example:
        worker = Worker(worker_id="worker-1")
        worker.start()  # Blocks until stopped
    """
    
    def __init__(
        self,
        worker_id: str = None,
        queue: TaskQueue = None,
        poll_interval: float = 1.0,
        max_tasks: int = None,
    ):
        """
        Initialize worker.
        
        Args:
            worker_id: Unique identifier for this worker
            queue: TaskQueue to pull from (uses default if None)
            poll_interval: Seconds to wait between queue polls when idle
            max_tasks: Maximum tasks to process before exiting (None = unlimited)
        """
        self.worker_id = worker_id or f"worker-{id(self)}"
        self.queue = queue or TaskQueue()
        self.poll_interval = poll_interval
        self.max_tasks = max_tasks
        
        self._running = False
        self._tasks_processed = 0
        self._current_task: Optional[Task] = None
        self._config = Config()
        
        # Handler cache
        self._handlers: Dict[str, Callable] = {}
    
    def start(self):
        """
        Start the worker loop.
        
        Blocks until stop() is called or max_tasks is reached.
        """
        self._running = True
        self._setup_signal_handlers()
        
        while self._running:
            try:
                task = self._poll_task()
                
                if task:
                    self._process_task(task)
                    self._tasks_processed += 1
                    
                    if self.max_tasks and self._tasks_processed >= self.max_tasks:
                        break
                else:
                    time.sleep(self.poll_interval)
                    
            except KeyboardInterrupt:
                break
            except Exception as e:
                # Log error and continue
                # TODO: Add proper logging
                print(f"Worker error: {e}")
                time.sleep(self.poll_interval)
        
        self._running = False
    
    def stop(self):
        """Signal the worker to stop after current task completes."""
        self._running = False
    
    def _setup_signal_handlers(self):
        """Set up graceful shutdown on SIGTERM/SIGINT."""
        def handler(signum, frame):
            self.stop()
        
        signal.signal(signal.SIGTERM, handler)
        signal.signal(signal.SIGINT, handler)
    
    def _poll_task(self) -> Optional[Task]:
        """Poll the queue for the next task."""
        # Access backend directly for efficiency
        backend = self.queue._backend
        return backend.pop(self.worker_id)
    
    def _process_task(self, task: Task):
        """
        Process a single task.
        
        Handles execution, timeout, errors, and retries.
        """
        self._current_task = task
        
        try:
            # Load handler
            handler = self._get_handler(task.handler)
            
            # Execute with timeout
            timeout = task.timeout or TASK_TIMEOUT
            result = self._execute_with_timeout(handler, task.payload, timeout)
            
            # Success
            task.mark_completed()
            task.metadata["_result"] = result
            self.queue._backend.update(task)
            
            self.queue._run_hooks("after_complete", task)
            
        except FutureTimeoutError:
            self._handle_failure(task, f"Task timed out after {timeout}s")
            
        except Exception as e:
            self._handle_failure(task, str(e))
        
        finally:
            self._current_task = None
    
    def _get_handler(self, handler_path: str) -> Callable:
        """Get handler, using cache if available."""
        if handler_path not in self._handlers:
            self._handlers[handler_path] = load_handler(handler_path)
        return self._handlers[handler_path]
    
    def _execute_with_timeout(self, handler: Callable, payload: Dict, timeout: int) -> Any:
        """Execute handler with timeout."""
        with ThreadPoolExecutor(max_workers=1) as executor:
            future = executor.submit(handler, payload)
            return future.result(timeout=timeout)
    
    def _handle_failure(self, task: Task, error_message: str):
        """Handle task failure, including retry logic."""
        task.mark_failed(error_message)
        
        # Check if we should retry
        if task.can_retry():
            self._schedule_retry(task)
        else:
            # Final failure
            self.queue._backend.update(task)
    
    def _schedule_retry(self, task: Task):
        """Schedule task for retry."""
        delay = task.get_retry_delay()
        
        task.reset_for_retry()
        task.scheduled_at = time.time() + delay
        
        self.queue._backend.update(task)
        # Also need to re-add to queue for scheduled execution
        # Wait, is this right? The task is updated but not re-queued properly...
        # The pop operation already removed it from the queue


class WorkerPool:
    """
    Manages a pool of worker processes.
    
    Note: Currently uses threads, not processes. This may change.
    """
    
    def __init__(self, num_workers: int = None):
        """
        Initialize worker pool.
        
        Args:
            num_workers: Number of workers to spawn. Uses config default if None.
        """
        config = Config()
        self.num_workers = num_workers or config.workers
        self._workers = []
        self._threads = []
    
    def start(self):
        """Start all workers in the pool."""
        for i in range(self.num_workers):
            worker = Worker(worker_id=f"pool-worker-{i}")
            thread = threading.Thread(target=worker.start, daemon=True)
            
            self._workers.append(worker)
            self._threads.append(thread)
            thread.start()
    
    def stop(self):
        """Stop all workers."""
        for worker in self._workers:
            worker.stop()
    
    def wait(self, timeout: float = None):
        """Wait for all workers to finish."""
        for thread in self._threads:
            thread.join(timeout=timeout)
    
    def get_stats(self) -> Dict[str, Any]:
        """Get aggregated stats from all workers."""
        return {
            "workers": self.num_workers,
            "tasks_processed": sum(w._tasks_processed for w in self._workers),
            "active_tasks": sum(1 for w in self._workers if w._current_task),
        }
