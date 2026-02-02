# Issue: Add Execution Trace Flight Recorder + Sandbox Guardrails

## Summary

Add a first-class execution trace for graph runs (per-node inputs/outputs, memory diffs,
timing, tokens, routing) with size limits and secret redaction. Also harden CodeSandbox
against simple bypasses (aliasing `__import__`, overriding `__builtins__` via inputs).

## Affected Code

- `core/framework/graph/executor.py`
- `core/framework/graph/trace.py` (new)
- `core/framework/graph/code_sandbox.py`
- `core/framework/graph/__init__.py`
- `core/tests/test_graph_executor.py`
- `core/tests/test_flexible_executor.py`

## Problem

1. **Observability gap**: There is no structured, inspectable trace of node execution.
   Debugging and evaluation require reading logs, which is brittle and hard to parse.
2. **Sandbox bypass risk**: CodeSandbox blocks `import` statements, but it still allows
   referencing `__import__` via name aliasing and allows inputs to override `__builtins__`,
   which can reintroduce dangerous builtins.

## Root Cause

- GraphExecutor only logs to `logger` and returns coarse metrics, so callers cannot
  programmatically inspect node-level state transitions.
- CodeSandbox validates AST nodes but does not block direct references to `__import__`,
  and it merges `inputs` into the namespace without filtering reserved keys.

## Proposed Solution

### Trace Flight Recorder
- Add `TraceConfig`, `ExecutionTrace`, and `TraceEvent` types.
- When enabled, GraphExecutor emits TraceEvent per node:
  - Inputs/outputs (sanitized)
  - Memory snapshot before/after + diff
  - Timing, tokens, latency
  - Routing decision (next node)
- Provide redaction by key and value truncation to keep traces safe and bounded.

### Sandbox Guardrails
- Block any AST `Name` references to `__import__`.
- Ignore reserved keys (`__builtins__`, `__import__`) when merging `inputs` into the
  sandbox namespace.

## Acceptance Criteria

- Trace is opt-in via config, returned on `ExecutionResult.trace`.
- Each node execution produces a TraceEvent with memory diff and duration.
- Redaction and truncation are applied to captured values.
- Sandbox bypass attempts fail and are covered by tests.

## Impact

- Stronger debugging and evaluation for goal-driven agents.
- Harder sandbox escapes from generated code.
