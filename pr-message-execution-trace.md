## Summary

Add an execution trace flight recorder to GraphExecutor and harden CodeSandbox input
handling against `__import__` aliasing and `__builtins__` overrides.

## Changes

- Added `TraceConfig`, `ExecutionTrace`, and `TraceEvent` with bounded sanitization and
  memory diff helpers (`core/framework/graph/trace.py`).
- Added opt-in tracing in GraphExecutor and returned trace data on ExecutionResult
  (`core/framework/graph/executor.py`).
- Exported trace types in `core/framework/graph/__init__.py`.
- Hardened CodeSandbox validator and namespace assembly to block common bypasses
  (`core/framework/graph/code_sandbox.py`).
- Added tests for trace diff capture and sandbox bypass attempts
  (`core/tests/test_graph_executor.py`, `core/tests/test_flexible_executor.py`).

## Tests

- `cd core; ruff check .`
- `cd core; ruff format --check .`
- `cd core; python -m pytest tests/ -q`
