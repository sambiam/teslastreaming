"""Sensor platform for Tesla Fleet Telemetry."""

from __future__ import annotations

import json
import logging
from typing import Any, Callable, Dict

from homeassistant.components.sensor import SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.util import slugify

from .const import DOMAIN, SIGNAL_NEW_SENSOR
from .entity import TeslaTelemetryEntity
from .models import RuntimeData

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: Callable[[list], None]
) -> None:
    """Set up Tesla Fleet Telemetry sensors."""
    runtime: RuntimeData = hass.data[DOMAIN][entry.entry_id]
    entities: list[SensorEntity] = []

    for vin, fields in runtime.discovered_metrics.items():
        entities.extend(
            TeslaMetricSensor(runtime, vin, field, slug=None) for field in fields
        )
    for vin, fields in runtime.discovered_alert_history.items():
        entities.extend(
            TeslaAlertHistorySensor(runtime, vin, field, slug=None) for field in fields
        )
    for vin, fields in runtime.discovered_errors.items():
        entities.extend(
            TeslaErrorSensor(runtime, vin, field, slug=None) for field in fields
        )

    if entities:
        async_add_entities(entities)

    @callback
    def _handle_discovery(entry_id: str, discovery: Dict[str, Any]) -> None:
        if entry_id != runtime.entry_id:
            return
        entity: SensorEntity | None = None
        if discovery["type"] == "metric":
            entity = TeslaMetricSensor(runtime, discovery["vin"], discovery["field"], discovery["slug"])
        elif discovery["type"] == "alert_history":
            entity = TeslaAlertHistorySensor(
                runtime, discovery["vin"], discovery["field"], discovery["slug"]
            )
        elif discovery["type"] == "error":
            entity = TeslaErrorSensor(runtime, discovery["vin"], discovery["field"], discovery["slug"])
        if entity:
            async_add_entities([entity])

    entry.async_on_unload(async_dispatcher_connect(hass, SIGNAL_NEW_SENSOR, _handle_discovery))


class TeslaMetricSensor(TeslaTelemetryEntity, SensorEntity):
    """Representation of a telemetry metric."""

    _attr_has_entity_name = True

    def __init__(self, runtime: RuntimeData, vin: str, field: str, slug: str | None) -> None:
        """Initialize metric sensor."""
        super().__init__(runtime, vin)
        self._field = field
        self._attr_unique_id = slug or slugify(f"{vin}_{field}")
        self._attr_name = f"{self._vehicle_name} {self._field}"

    @property
    def native_value(self) -> Any:
        """Return the metric value."""
        value = self._coordinator.state.metrics.get(self._field)
        if isinstance(value, (dict, list)):
            try:
                return json.dumps(value, separators=(",", ":"))
            except (TypeError, ValueError):
                return str(value)
        return value

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """Return extra attributes with raw payload when structured."""
        value = self._coordinator.state.metrics.get(self._field)
        if isinstance(value, (dict, list)):
            return {"raw": value}
        return None


class TeslaAlertHistorySensor(TeslaTelemetryEntity, SensorEntity):
    """Alert history as sensor."""

    _attr_has_entity_name = True

    def __init__(self, runtime: RuntimeData, vin: str, alert: str, slug: str | None) -> None:
        """Initialize alert history sensor."""
        super().__init__(runtime, vin)
        self._alert = alert
        self._attr_unique_id = slug or slugify(f"{vin}_alert_history_{alert}")
        self._attr_name = f"{self._vehicle_name} alert history {self._alert}"

    @property
    def native_value(self) -> Any:
        """Return alert history value."""
        value = self._coordinator.state.alerts_history.get(self._alert)
        if isinstance(value, (dict, list)):
            try:
                return json.dumps(value, separators=(",", ":"))
            except (TypeError, ValueError):
                return str(value)
        return value

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """Provide structured payload."""
        value = self._coordinator.state.alerts_history.get(self._alert)
        if isinstance(value, (dict, list)):
            return {"raw": value}
        return None


class TeslaErrorSensor(TeslaTelemetryEntity, SensorEntity):
    """Error sensor."""

    _attr_has_entity_name = True

    def __init__(self, runtime: RuntimeData, vin: str, error: str, slug: str | None) -> None:
        """Initialize error sensor."""
        super().__init__(runtime, vin)
        self._error = error
        self._attr_unique_id = slug or slugify(f"{vin}_error_{error}")
        self._attr_name = f"{self._vehicle_name} error {self._error}"

    @property
    def native_value(self) -> Any:
        """Return the error name as state."""
        return self._error

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """Return error payload attributes."""
        value = self._coordinator.state.errors.get(self._error)
        if value is None:
            return None
        if isinstance(value, dict):
            return value
        return {"raw": value}
