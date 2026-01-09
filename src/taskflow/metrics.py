"""
Metrics collection and monitoring.
"""

import time
import threading
from typing import Dict, Any, Optional
from collections import defaultdict
from dataclasses import dataclass, field


@dataclass
class TaskMetrics:
    """Metrics for a single task execution."""
    task_id: str
    handler: str
    start_time: float
    end_time: Optional[float] = None
    success: bool = False
    error: Optional[str] = None
    
    @property
    def duration(self) -> Optional[float]:
        if self.end_time:
            return self.end_time - self.start_time
        return None


class MetricsCollector:
    """
    Collects and aggregates metrics for task processing.
    
    Thread-safe metrics collection for monitoring worker performance.
    
    Note: Metrics are stored in memory and lost on restart.
    For production use, consider exporting to an external system.
    """
    
    _instance = None
    _lock = threading.Lock()
    
    def __new__(cls):
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
                    cls._instance._initialized = False
        return cls._instance
    
    def __init__(self):
        if self._initialized:
            return
        
        self._task_metrics: Dict[str, TaskMetrics] = {}
        self._handler_stats: Dict[str, Dict[str, Any]] = defaultdict(lambda: {
            "count": 0,
            "success": 0,
            "failure": 0,
            "total_duration": 0.0,
        })
        self._lock = threading.Lock()
        self._initialized = True
    
    def record_start(self, task_id: str, handler: str):
        """Record task start."""
        with self._lock:
            self._task_metrics[task_id] = TaskMetrics(
                task_id=task_id,
                handler=handler,
                start_time=time.time(),
            )
    
    def record_success(self, task_id: str):
        """Record successful task completion."""
        with self._lock:
            if task_id in self._task_metrics:
                metrics = self._task_metrics[task_id]
                metrics.end_time = time.time()
                metrics.success = True
                self._update_handler_stats(metrics)
    
    def record_failure(self, task_id: str, error: str):
        """Record task failure."""
        with self._lock:
            if task_id in self._task_metrics:
                metrics = self._task_metrics[task_id]
                metrics.end_time = time.time()
                metrics.success = False
                metrics.error = error
                self._update_handler_stats(metrics)
    
    def _update_handler_stats(self, metrics: TaskMetrics):
        """Update aggregated stats for handler."""
        stats = self._handler_stats[metrics.handler]
        stats["count"] += 1
        
        if metrics.success:
            stats["success"] += 1
        else:
            stats["failure"] += 1
        
        if metrics.duration:
            stats["total_duration"] += metrics.duration
    
    def get_handler_stats(self, handler: str) -> Dict[str, Any]:
        """Get stats for a specific handler."""
        with self._lock:
            stats = dict(self._handler_stats[handler])
            if stats["count"] > 0:
                stats["avg_duration"] = stats["total_duration"] / stats["count"]
                stats["success_rate"] = stats["success"] / stats["count"]
            else:
                stats["avg_duration"] = 0
                stats["success_rate"] = 0
            return stats
    
    def get_all_stats(self) -> Dict[str, Dict[str, Any]]:
        """Get stats for all handlers."""
        with self._lock:
            return {
                handler: self.get_handler_stats(handler)
                for handler in self._handler_stats
            }
    
    def get_recent_tasks(self, limit: int = 100) -> list:
        """Get recent task metrics."""
        with self._lock:
            tasks = sorted(
                self._task_metrics.values(),
                key=lambda t: t.start_time,
                reverse=True,
            )
            return [
                {
                    "task_id": t.task_id,
                    "handler": t.handler,
                    "duration": t.duration,
                    "success": t.success,
                    "error": t.error,
                }
                for t in tasks[:limit]
            ]
    
    def reset(self):
        """Clear all metrics."""
        with self._lock:
            self._task_metrics.clear()
            self._handler_stats.clear()


# Global metrics instance
# Usage: from taskflow.metrics import metrics
# metrics.record_start(task_id, handler)
metrics = MetricsCollector()
