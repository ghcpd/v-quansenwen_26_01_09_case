# ADR-003: Backend Abstraction

**Status:** Accepted

**Date:** 2024-02

## Context

Different deployment environments require different storage backends. Development needs simplicity, production needs durability.

## Decision

We will create a `Backend` abstract base class with implementations for:

1. `MemoryBackend` - In-memory storage for development
2. `RedisBackend` - Redis-based storage for production
3. `PostgresBackend` - PostgreSQL storage (planned)

Each backend must implement the core operations: push, pop, get, update, delete, list_tasks.

## Consequences

### Positive
- Easy to add new backends
- Testable with in-memory backend
- Production deployments can choose appropriate storage

### Negative
- Subtle semantic differences between backends
- Testing all backends equally is challenging

## Known Differences Between Backends

| Operation | MemoryBackend | RedisBackend |
|-----------|---------------|--------------|
| `pop` atomicity | Thread-safe | Race condition exists |
| Priority ordering | Strict | Strict |
| FIFO within priority | Guaranteed | Generally guaranteed |
| Scheduled task handling | Checked on pop | Checked on pop |

## Future Considerations

- Should we standardize semantics across backends more strictly?
- Do we need distributed locking for RedisBackend.pop()?
- PostgresBackend could use SELECT FOR UPDATE for true atomicity
