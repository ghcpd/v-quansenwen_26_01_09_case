"""
Example: Basic task submission and processing.

This example demonstrates:
- Creating a TaskQueue
- Submitting tasks with different priorities
- Processing tasks with a worker
"""

from taskflow import TaskQueue, Task, Worker
from taskflow.queue import MemoryBackend


def main():
    # Create queue with in-memory backend
    backend = MemoryBackend()
    queue = TaskQueue(backend=backend)
    
    # Submit some tasks
    print("Submitting tasks...")
    
    # Normal priority task
    task1 = Task(
        handler="examples.handlers.process_order",
        payload={"order_id": 1001},
    )
    queue.submit(task1)
    
    # High priority task
    task2 = Task(
        handler="examples.handlers.send_email",
        payload={
            "to": "user@example.com",
            "subject": "Order Confirmation",
            "body": "Your order has been received.",
        },
        priority="high",
    )
    queue.submit(task2)
    
    # Low priority cleanup task
    task3 = Task(
        handler="examples.handlers.cleanup_expired",
        payload={"max_age": 3600},
        priority="low",
    )
    queue.submit(task3)
    
    print(f"Queue depth: {queue.get_queue_depth()}")
    
    # Process tasks
    print("\nProcessing tasks...")
    worker = Worker(queue=queue, max_tasks=3)
    worker.start()
    
    print(f"\nProcessed {worker._tasks_processed} tasks")
    
    # Check final states
    print("\nTask states:")
    for task in [task1, task2, task3]:
        status = queue.get_status(task.task_id)
        print(f"  {task.handler}: {status}")


if __name__ == "__main__":
    main()
