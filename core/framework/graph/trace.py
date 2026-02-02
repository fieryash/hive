"""Execution trace utilities for graph runs."""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any

_DEFAULT_REDACT_KEY_SUBSTRINGS = {
    "api_key",
    "apikey",
    "auth",
    "bearer",
    "cookie",
    "credential",
    "key",
    "pass",
    "password",
    "secret",
    "session",
    "token",
}


@dataclass
class TraceConfig:
    """Configuration for execution tracing."""

    enabled: bool = False
    max_value_chars: int = 400
    max_collection_items: int = 50
    max_depth: int = 4
    redact_keys: set[str] = field(default_factory=set)
    redact_key_substrings: set[str] = field(default_factory=lambda: _DEFAULT_REDACT_KEY_SUBSTRINGS)
    capture_inputs: bool = True
    capture_outputs: bool = True
    capture_memory: bool = True

    def should_redact_key(self, key: str) -> bool:
        key_lower = key.lower()
        if key_lower in {k.lower() for k in self.redact_keys}:
            return True
        return any(fragment in key_lower for fragment in self.redact_key_substrings)


@dataclass
class TraceEvent:
    """Single node execution trace event."""

    node_id: str
    node_name: str
    node_type: str
    attempt: int
    input_keys: list[str]
    output_keys: list[str]
    started_at: float
    status: str = "started"
    ended_at: float | None = None
    duration_ms: int | None = None
    inputs: dict[str, Any] = field(default_factory=dict)
    outputs: dict[str, Any] = field(default_factory=dict)
    memory_before: dict[str, Any] = field(default_factory=dict)
    memory_after: dict[str, Any] = field(default_factory=dict)
    memory_diff: dict[str, Any] = field(default_factory=dict)
    tokens_used: int = 0
    latency_ms: int = 0
    error: str | None = None
    next_node: str | None = None
    route_reason: str | None = None

    def finalize(self, status: str, ended_at: float) -> None:
        self.status = status
        self.ended_at = ended_at
        self.duration_ms = int((ended_at - self.started_at) * 1000)


@dataclass
class ExecutionTrace:
    """Trace data for a single graph execution."""

    config: TraceConfig
    run_id: str | None = None
    goal_id: str | None = None
    graph_id: str | None = None
    started_at: float = field(default_factory=time.time)
    ended_at: float | None = None
    events: list[TraceEvent] = field(default_factory=list)

    def finish(self) -> None:
        self.ended_at = time.time()


def snapshot_memory(memory: Any, keys: set[str], config: TraceConfig) -> dict[str, Any]:
    """Snapshot memory values for the provided keys."""
    if not config.capture_memory:
        return {}
    snapshot: dict[str, Any] = {}
    for key in sorted(keys):
        try:
            value = memory.read(key)
        except Exception:
            value = "<unreadable>"
        snapshot[key] = sanitize_value(value, config)
    return snapshot


def diff_snapshots(before: dict[str, Any], after: dict[str, Any]) -> dict[str, Any]:
    """Compute a diff between two memory snapshots."""
    diff: dict[str, Any] = {}
    keys = set(before) | set(after)
    for key in sorted(keys):
        before_value = before.get(key)
        after_value = after.get(key)
        if before_value != after_value:
            diff[key] = {"before": before_value, "after": after_value}
    return diff


def sanitize_value(
    value: Any,
    config: TraceConfig,
    depth: int = 0,
    seen: set[int] | None = None,
) -> Any:
    """Make values safe and bounded for trace storage."""
    if seen is None:
        seen = set()

    if id(value) in seen:
        return "<cycle>"

    if depth > config.max_depth:
        return "<max_depth>"

    if value is None or isinstance(value, (int, float, bool)):
        return value

    if isinstance(value, str):
        return _truncate_string(value, config.max_value_chars)

    if isinstance(value, bytes):
        return f"<bytes:{len(value)}>"

    if isinstance(value, dict):
        seen.add(id(value))
        sanitized: dict[str, Any] = {}
        items = list(value.items())[: config.max_collection_items]
        for key, item in items:
            key_str = str(key)
            if config.should_redact_key(key_str):
                sanitized[key_str] = "<redacted>"
            else:
                sanitized[key_str] = sanitize_value(item, config, depth + 1, seen)
        if len(value) > config.max_collection_items:
            sanitized["__truncated__"] = f"... {len(value) - config.max_collection_items} more"
        seen.discard(id(value))
        return sanitized

    if isinstance(value, (list, tuple, set)):
        seen.add(id(value))
        items = list(value)[: config.max_collection_items]
        sanitized_list = [sanitize_value(item, config, depth + 1, seen) for item in items]
        if len(value) > config.max_collection_items:
            sanitized_list.append(f"... {len(value) - config.max_collection_items} more")
        seen.discard(id(value))
        return sanitized_list

    return _truncate_string(repr(value), config.max_value_chars)


def _truncate_string(value: str, max_chars: int) -> str:
    if len(value) <= max_chars:
        return value
    if max_chars <= 3:
        return value[:max_chars]
    return value[: max_chars - 3] + "..."
