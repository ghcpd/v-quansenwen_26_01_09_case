"""
Example: Scheduled and recurring tasks.

This example demonstrates:
- Creating one-time delayed tasks
- Setting up recurring tasks
- Using the Scheduler

Note: The scheduler needs to be run periodically (e.g., from a background thread).
"""

import time
import threading

from taskflow import TaskQueue
from taskflow.queue import MemoryBackend
from taskflow.scheduler import Scheduler, Schedule, ScheduleType


def run_scheduler_loop(scheduler, duration=30):
    """Run the scheduler loop for a specified duration."""
    end_time = time.time() + duration
    
    while time.time() < end_time:
        scheduler.run_pending()
        time.sleep(1)


def main():
    # Set up queue and scheduler
    backend = MemoryBackend()
    queue = TaskQueue(backend=backend)
    scheduler = Scheduler(queue=queue)
    
    # One-time delayed task (runs after 5 seconds)
    delayed = Schedule(
        schedule_type=ScheduleType.ONCE,
        handler="examples.handlers.send_email",
        payload={"to": "admin@example.com", "subject": "Delayed notification"},
        delay=5,
    )
    scheduler.add_schedule("delayed-email", delayed)
    
    # Recurring task (every 10 seconds)
    recurring = Schedule(
        schedule_type=ScheduleType.INTERVAL,
        handler="examples.handlers.cleanup_expired",
        payload={"max_age": 300},
        interval=10,
        max_runs=3,  # Only run 3 times
    )
    scheduler.add_schedule("periodic-cleanup", recurring)
    
    print("Starting scheduler...")
    print("Schedules:")
    for s in scheduler.list_schedules():
        print(f"  - {s['id']}: {s['type']}")
    
    # Run scheduler in background
    scheduler_thread = threading.Thread(
        target=run_scheduler_loop,
        args=(scheduler, 35),
        daemon=True,
    )
    scheduler_thread.start()
    
    # Simulate running for a while
    time.sleep(35)
    
    print("\nFinal schedule status:")
    for s in scheduler.list_schedules():
        print(f"  - {s['id']}: {s['runs']} runs")
    
    print(f"\nQueue depth: {queue.get_queue_depth()}")


if __name__ == "__main__":
    main()
