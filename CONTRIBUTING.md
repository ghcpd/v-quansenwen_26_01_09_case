# Contributing to TaskFlow

Thank you for your interest in contributing to TaskFlow!

## Getting Started

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Submit a pull request

## Code Style

We follow PEP 8 with some modifications. Please run the linter before submitting.

## Testing

Please add tests for new functionality. We aim for reasonable coverage on critical paths.

## Priority Handling Changes

If you're modifying priority-related code, please be aware that some users depend on the current ordering behavior. The priority system was designed to be flexible, so changes should maintain backward compatibility where possible.

## Task State Transitions

The task state machine is central to TaskFlow. Any changes to state transitions should be discussed first, as downstream systems may have assumptions about the current behavior.

## Retry Logic

The retry system has evolved over several releases. Some edge cases around retry eligibility were intentionally left flexible to accommodate different use cases. If you're changing retry behavior, consider the impact on existing deployments.

## Storage Backends

Each storage backend may have slightly different semantics. This is somewhat intentional to allow backends to leverage their native capabilities. New backends should aim for reasonable consistency with existing ones.

## Questions

If you're unsure about something, feel free to open an issue for discussion.
