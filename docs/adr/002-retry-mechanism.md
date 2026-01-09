# ADR-002: Retry Mechanism

**Status:** Accepted

**Date:** 2024-04

## Context

Tasks can fail for various reasons. We need a retry mechanism that handles transient failures without creating infinite loops.

## Decision

We will implement automatic retries with exponential backoff:

1. Default retry limit: 3 attempts
2. Backoff: 2^attempt seconds (capped at 1 hour)
3. Only failed tasks are eligible for retry

## Consequences

### Positive
- Handles transient failures automatically
- Prevents overwhelming failed services

### Negative
- Delayed execution for genuinely failed tasks
- Additional complexity in state management

## Open Questions

- Should tasks in `timeout` state be retryable? Currently they are, but this may not be the right default.
- How should `cancelled` tasks interact with retry? Manual retry via API currently allows it.
- Is the retry count inclusive or exclusive of the initial attempt?

## Implementation Notes

The retry logic is split between `Task.can_retry()` and `Worker._schedule_retry()`. There's a potential issue where `reset_for_retry()` doesn't properly re-queue the task in all backends.

See also: Issue #47 (retry count off-by-one)
