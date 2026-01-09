"""
Scheduling utilities for delayed and recurring tasks.
"""

import time
from typing import Optional, Callable, Dict, Any, List
from dataclasses import dataclass
from enum import Enum

from .task import Task
from .queue import TaskQueue


class ScheduleType(Enum):
    """Types of schedules supported."""
    ONCE = "once"
    INTERVAL = "interval"
    CRON = "cron"


@dataclass
class Schedule:
    """
    Defines a task schedule.
    
    Supports one-time delayed execution, interval-based recurrence,
    and cron-style scheduling.
    """
    
    schedule_type: ScheduleType
    handler: str
    payload: Dict[str, Any] = None
    
    # For ONCE - seconds from now
    delay: float = 0
    
    # For INTERVAL - seconds between runs
    interval: float = None
    
    # For CRON - cron expression
    cron: str = None
    
    # Shared options
    priority: str = "normal"
    max_retries: int = None
    
    # Recurrence options
    max_runs: int = None  # None = unlimited
    end_time: float = None  # Unix timestamp
    
    def get_next_run_time(self, last_run: float = None) -> Optional[float]:
        """
        Calculate next run time based on schedule type.
        
        Returns None if schedule has ended.
        """
        now = time.time()
        
        if self.schedule_type == ScheduleType.ONCE:
            if last_run:
                return None  # Already ran
            return now + self.delay
        
        elif self.schedule_type == ScheduleType.INTERVAL:
            if last_run:
                next_time = last_run + self.interval
            else:
                next_time = now + self.delay
            
            # Check end conditions
            if self.end_time and next_time > self.end_time:
                return None
            
            return next_time
        
        elif self.schedule_type == ScheduleType.CRON:
            # TODO: Implement cron parsing
            # For now, just treat it like an interval
            return now + 60
        
        return None


class Scheduler:
    """
    Manages scheduled and recurring tasks.
    
    The scheduler runs as a background thread, checking for
    due schedules and submitting tasks.
    """
    
    def __init__(self, queue: TaskQueue = None):
        self.queue = queue or TaskQueue()
        self._schedules: Dict[str, Schedule] = {}
        self._last_runs: Dict[str, float] = {}
        self._run_counts: Dict[str, int] = {}
        self._running = False
    
    def add_schedule(self, schedule_id: str, schedule: Schedule) -> str:
        """
        Add a new schedule.
        
        Args:
            schedule_id: Unique identifier for this schedule
            schedule: Schedule configuration
            
        Returns:
            The schedule ID.
        """
        self._schedules[schedule_id] = schedule
        self._run_counts[schedule_id] = 0
        return schedule_id
    
    def remove_schedule(self, schedule_id: str) -> bool:
        """Remove a schedule."""
        if schedule_id in self._schedules:
            del self._schedules[schedule_id]
            self._last_runs.pop(schedule_id, None)
            self._run_counts.pop(schedule_id, None)
            return True
        return False
    
    def run_pending(self):
        """
        Check and run any pending schedules.
        
        Call this periodically from a background thread or timer.
        """
        now = time.time()
        
        for schedule_id, schedule in list(self._schedules.items()):
            last_run = self._last_runs.get(schedule_id)
            next_run = schedule.get_next_run_time(last_run)
            
            if next_run is None:
                # Schedule ended
                self.remove_schedule(schedule_id)
                continue
            
            if next_run <= now:
                self._execute_schedule(schedule_id, schedule)
    
    def _execute_schedule(self, schedule_id: str, schedule: Schedule):
        """Create and submit task for a schedule."""
        # Check max_runs limit
        if schedule.max_runs:
            if self._run_counts.get(schedule_id, 0) >= schedule.max_runs:
                self.remove_schedule(schedule_id)
                return
        
        task = Task(
            handler=schedule.handler,
            payload=schedule.payload or {},
            priority=schedule.priority,
            max_retries=schedule.max_retries,
            metadata={"_schedule_id": schedule_id},
        )
        
        self.queue.submit(task)
        self._last_runs[schedule_id] = time.time()
        self._run_counts[schedule_id] = self._run_counts.get(schedule_id, 0) + 1
    
    def list_schedules(self) -> List[Dict[str, Any]]:
        """List all active schedules."""
        result = []
        for schedule_id, schedule in self._schedules.items():
            result.append({
                "id": schedule_id,
                "type": schedule.schedule_type.value,
                "handler": schedule.handler,
                "runs": self._run_counts.get(schedule_id, 0),
                "last_run": self._last_runs.get(schedule_id),
            })
        return result
