"""Runtime data structures for Tesla Fleet Telemetry."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable

from .coordinator import TeslaTelemetryCoordinator


@dataclass
class RuntimeData:
    """Hold runtime data for a config entry."""

    entry_id: str
    coordinators: dict[str, TeslaTelemetryCoordinator]
    options: dict[str, Any]
    discovered_metrics: dict[str, set[str]] = field(default_factory=dict)
    discovered_alert_current: dict[str, set[str]] = field(default_factory=dict)
    discovered_alert_history: dict[str, set[str]] = field(default_factory=dict)
    discovered_errors: dict[str, set[str]] = field(default_factory=dict)
    connectivity_seen: set[str] = field(default_factory=set)
    unsub_mqtt: list[Callable[[], None]] = field(default_factory=list)
    unsub_stale: Callable[[], None] | None = None
    device_identifiers: dict[str, set[tuple[str, str]]] = field(default_factory=dict)
