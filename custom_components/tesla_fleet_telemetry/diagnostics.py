"""Diagnostics for Tesla Fleet Telemetry."""

from __future__ import annotations

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .const import (
    CONF_MQTT_TOPIC_BASE,
    CONF_VINS,
    DOMAIN,
)
from .models import RuntimeData

TO_REDACT: set[str] = set()


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: ConfigEntry
) -> dict[str, Any]:
    """Return diagnostics for a config entry."""
    runtime: RuntimeData = hass.data[DOMAIN][entry.entry_id]
    base = runtime.options.get(CONF_MQTT_TOPIC_BASE, "").strip("/")
    topic_prefix = f"{base}/" if base else ""
    telemetry: dict[str, Any] = {}
    for vin, coordinator in runtime.coordinators.items():
        telemetry[vin] = {
            "last_seen": coordinator.state.last_seen,
            "metrics_sample": _sample_dict(coordinator.state.metrics),
            "alerts_current_sample": _sample_dict(coordinator.state.alerts_current),
            "alerts_history_sample": _sample_dict(coordinator.state.alerts_history),
            "errors_sample": _sample_dict(coordinator.state.errors),
            "connectivity": coordinator.state.connectivity,
        }

    data = {
        "topic_base": base,
        "vins": runtime.options.get(CONF_VINS, []),
        "subscription_topics": {
            "metrics": f"{topic_prefix}+/v/+",
            "connectivity": f"{topic_prefix}+/connectivity",
            "alerts_current": f"{topic_prefix}+/alerts/+/current",
            "alerts_history": f"{topic_prefix}+/alerts/+/history",
            "errors": f"{topic_prefix}+/errors/+",
        },
        "telemetry": telemetry,
    }
    return async_redact_data(data, TO_REDACT)


def _sample_dict(source: dict[str, Any], limit: int = 10) -> dict[str, Any]:
    """Return a small sample of a dict."""
    sample: dict[str, Any] = {}
    for idx, (key, value) in enumerate(source.items()):
        if idx >= limit:
            break
        sample[key] = value
    return sample
