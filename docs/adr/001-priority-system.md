# ADR-001: Priority System Design

**Status:** Accepted (with amendments)

**Date:** 2024-03

## Context

We need a way to prioritize tasks so that important work is processed first. Different users have different requirements for priority granularity.

## Decision

We will support both string-based priority levels and integer priorities:

1. **String priorities**: `critical`, `high`, `normal`, `low`
2. **Integer priorities**: Any integer value (higher = more priority)

String priorities map to predefined integer values:
- critical → 100
- high → 75
- normal → 50
- low → 25

## Consequences

### Positive
- Simple API for most use cases (string priorities)
- Flexibility for advanced use cases (integer priorities)

### Negative
- Two systems to maintain
- Potential confusion about mixing strings and integers

## Amendments

### 2024-06
Added support for `TASKFLOW_PRIORITY_MODE` configuration option. When set to "strict", only predefined string priorities are accepted. 

*Note: This feature was partially implemented. Current behavior may vary.*

### 2024-08
Discussed adding `urgent` priority level above `critical`. Decision deferred pending user feedback.
