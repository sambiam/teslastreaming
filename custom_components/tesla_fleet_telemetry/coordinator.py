"""Telemetry coordinator for Tesla Fleet Telemetry."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import timedelta
from typing import Any

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.util import dt as dt_util

from .const import coordinator_signal


@dataclass
class TelemetryState:
    """In-memory telemetry snapshot for a VIN."""

    last_seen: Any | None = None
    metrics: dict[str, Any] = field(default_factory=dict)
    alerts_current: dict[str, Any] = field(default_factory=dict)
    alerts_history: dict[str, Any] = field(default_factory=dict)
    errors: dict[str, Any] = field(default_factory=dict)
    connectivity: Any | None = None


class TeslaTelemetryCoordinator:
    """Lightweight coordinator that tracks telemetry per VIN."""

    def __init__(self, hass: HomeAssistant, vin: str, expire_after: int) -> None:
        """Initialize coordinator."""
        self.hass = hass
        self.vin = vin
        self.expire_after = expire_after
        self.state = TelemetryState()
        self._available: bool = False

    @property
    def available(self) -> bool:
        """Return whether data is fresh."""
        return self._available

    def _update_last_seen(self) -> None:
        """Update last seen timestamp and availability."""
        now = dt_util.utcnow()
        self.state.last_seen = now
        if not self._available:
            self._available = True
        self._dispatch()

    @callback
    def _dispatch(self) -> None:
        """Notify listeners for this VIN."""
        async_dispatcher_send(self.hass, coordinator_signal(self.vin))

    def update_metric(self, field: str, value: Any) -> None:
        """Update metric data."""
        self.state.metrics[field] = value
        self._update_last_seen()

    def update_alert_current(self, name: str, value: Any) -> None:
        """Update current alert data."""
        self.state.alerts_current[name] = value
        self._update_last_seen()

    def update_alert_history(self, name: str, value: Any) -> None:
        """Update alert history."""
        self.state.alerts_history[name] = value
        self._update_last_seen()

    def update_error(self, name: str, value: Any) -> None:
        """Update error data."""
        self.state.errors[name] = value
        self._update_last_seen()

    def update_connectivity(self, value: Any) -> None:
        """Update connectivity data."""
        self.state.connectivity = value
        self._update_last_seen()

    def check_expired(self) -> None:
        """Check if telemetry is stale and update availability."""
        if self.state.last_seen is None:
            return
        now = dt_util.utcnow()
        expired = now - self.state.last_seen > timedelta(seconds=self.expire_after)
        if expired and self._available:
            self._available = False
            self._dispatch()
        elif not expired and not self._available:
            # Telemetry arrived but availability flag was stale.
            self._available = True
            self._dispatch()
