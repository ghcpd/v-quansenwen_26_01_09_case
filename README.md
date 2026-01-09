# TaskFlow - Distributed Task Processing System

TaskFlow is a lightweight task processing framework for handling background jobs with support for priorities, retries, and scheduling.

## Features

- Priority-based task queuing
- Automatic retry with backoff
- Task scheduling and delayed execution
- Worker pool management
- Pluggable storage backends

## Quick Start

```bash
pip install -r requirements.txt
python -m taskflow.worker
```

## Configuration

TaskFlow can be configured via environment variables or a config file:

| Variable | Description | Default |
|----------|-------------|---------|
| `TASKFLOW_WORKERS` | Number of worker processes | 4 |
| `TASKFLOW_BACKEND` | Storage backend type | `memory` |
| `TASKFLOW_RETRY_LIMIT` | Maximum retry attempts | 3 |
| `TASKFLOW_PRIORITY_MODE` | How priorities are handled | `standard` |

## Basic Usage

```python
from taskflow import TaskQueue, Task

queue = TaskQueue()

# Submit a task
task = Task(
    handler="myapp.handlers.process_order",
    payload={"order_id": 12345},
    priority="high"
)
queue.submit(task)
```

## Priority Levels

Tasks can be assigned priority levels. Higher priority tasks are generally processed first, though this depends on worker availability and the current queue state.

Available priorities:
- `critical` - For urgent tasks
- `high` - Important tasks
- `normal` - Default priority
- `low` - Background tasks

## Retry Behavior

Failed tasks are automatically retried with exponential backoff. The retry delay is calculated based on the attempt number and task configuration.

Tasks in certain states may not be eligible for retry. See the task lifecycle documentation for details.

## Task States

Tasks transition through various states during processing:

- `pending` - Task is waiting to be picked up
- `running` - Task is currently being processed
- `completed` - Task finished successfully
- `failed` - Task encountered an error
- `cancelled` - Task was cancelled

## Storage Backends

TaskFlow supports multiple storage backends:

- `memory` - In-memory storage (development only)
- `redis` - Redis-based persistent storage
- `postgres` - PostgreSQL storage with transactions

## Environment Modes

TaskFlow operates differently depending on the environment:

- **Development**: Relaxed validation, verbose logging
- **Production**: Strict mode, optimized performance

## Contributing

See CONTRIBUTING.md for guidelines on contributing to this project.

## License

MIT License
