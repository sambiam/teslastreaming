"""Binary sensors for Tesla Fleet Telemetry."""

from __future__ import annotations

import logging
from typing import Any, Callable, Dict

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.util import slugify

from .const import DOMAIN, SIGNAL_NEW_BINARY_SENSOR
from .entity import TeslaTelemetryEntity
from .models import RuntimeData

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: Callable[[list], None]
) -> None:
    """Set up binary sensors."""
    runtime: RuntimeData = hass.data[DOMAIN][entry.entry_id]
    entities: list[BinarySensorEntity] = []

    for vin in runtime.connectivity_seen:
        entities.append(TeslaConnectivitySensor(runtime, vin, slug=None))
    for vin, alerts in runtime.discovered_alert_current.items():
        entities.extend(
            TeslaAlertCurrentSensor(runtime, vin, alert, slug=None) for alert in alerts
        )

    if entities:
        async_add_entities(entities)

    @callback
    def _handle_discovery(entry_id: str, discovery: Dict[str, Any]) -> None:
        if entry_id != runtime.entry_id:
            return
        entity: BinarySensorEntity | None = None
        if discovery["type"] == "connectivity":
            entity = TeslaConnectivitySensor(runtime, discovery["vin"], discovery["slug"])
        elif discovery["type"] == "alert_current":
            entity = TeslaAlertCurrentSensor(
                runtime, discovery["vin"], discovery["name"], discovery["slug"]
            )
        if entity:
            async_add_entities([entity])

    entry.async_on_unload(async_dispatcher_connect(hass, SIGNAL_NEW_BINARY_SENSOR, _handle_discovery))


class TeslaConnectivitySensor(TeslaTelemetryEntity, BinarySensorEntity):
    """Connectivity binary sensor."""

    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY
    _attr_has_entity_name = True

    def __init__(self, runtime: RuntimeData, vin: str, slug: str | None) -> None:
        """Initialize connectivity sensor."""
        super().__init__(runtime, vin)
        self._attr_unique_id = slug or slugify(f"{vin}_connectivity")
        self._attr_name = f"{self._vehicle_name} connectivity"

    @property
    def is_on(self) -> bool:
        """Return connection state."""
        payload = self._coordinator.state.connectivity
        if isinstance(payload, dict):
            status = payload.get("Status") or payload.get("status")
            if isinstance(status, str):
                return status.lower() in {"online", "connected", "up", "ok", "true", "available"}
            if isinstance(status, (int, float, bool)):
                return bool(status)
        return bool(payload)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """Return full connectivity payload."""
        payload = self._coordinator.state.connectivity
        if payload is None:
            return None
        if isinstance(payload, dict):
            return payload
        return {"raw": payload}


class TeslaAlertCurrentSensor(TeslaTelemetryEntity, BinarySensorEntity):
    """Binary sensor for active alerts."""

    _attr_device_class = BinarySensorDeviceClass.PROBLEM
    _attr_has_entity_name = True

    def __init__(self, runtime: RuntimeData, vin: str, alert: str, slug: str | None) -> None:
        """Initialize alert current sensor."""
        super().__init__(runtime, vin)
        self._alert = alert
        self._attr_unique_id = slug or slugify(f"{vin}_alert_{alert}")
        self._attr_name = f"{self._vehicle_name} alert {self._alert}"

    @property
    def is_on(self) -> bool:
        """Return whether alert is active."""
        payload = self._coordinator.state.alerts_current.get(self._alert)
        if isinstance(payload, dict):
            ended_at = payload.get("EndedAt", payload.get("ended_at"))
            return ended_at in (None, "", 0)
        return bool(payload)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """Return payload attributes."""
        payload = self._coordinator.state.alerts_current.get(self._alert)
        if payload is None:
            return None
        if isinstance(payload, dict):
            return payload
        return {"raw": payload}
