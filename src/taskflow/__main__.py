"""
Entry point for running TaskFlow workers.

Usage:
    python -m taskflow.worker
    
Environment variables:
    TASKFLOW_WORKERS: Number of workers (default: 4)
    TASKFLOW_BACKEND: Storage backend (default: memory)
"""

import argparse
import sys

from .worker import WorkerPool
from .config import Config


def main():
    parser = argparse.ArgumentParser(description="TaskFlow Worker")
    parser.add_argument(
        "--workers", "-w",
        type=int,
        help="Number of workers",
    )
    parser.add_argument(
        "--backend", "-b",
        choices=["memory", "redis", "postgres"],
        help="Storage backend",
    )
    
    args = parser.parse_args()
    
    # Override config from command line
    config = Config()
    if args.workers:
        config.workers = args.workers
    if args.backend:
        config.backend = args.backend
    
    print(f"Starting TaskFlow with {config.workers} workers...")
    print(f"Backend: {config.backend}")
    print(f"Environment: {config.env}")
    
    pool = WorkerPool(num_workers=config.workers)
    
    try:
        pool.start()
        pool.wait()
    except KeyboardInterrupt:
        print("\nShutting down...")
        pool.stop()
        pool.wait(timeout=10)
    
    print("TaskFlow stopped.")


if __name__ == "__main__":
    main()
