"""Shared entity helpers for Tesla Fleet Telemetry."""

from __future__ import annotations

from typing import Callable

from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity import Entity
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.core import callback

from .const import (
    CONF_FRIENDLY_NAME_TEMPLATE,
    DEFAULT_FRIENDLY_NAME_TEMPLATE,
    DOMAIN,
    coordinator_signal,
)
from .models import RuntimeData


class TeslaTelemetryEntity(Entity):
    """Base entity for Tesla Fleet Telemetry."""

    _attr_should_poll = False

    def __init__(self, runtime: RuntimeData, vin: str) -> None:
        """Initialize common entity pieces."""
        self._runtime = runtime
        self._vin = vin
        self._coordinator = runtime.coordinators[vin]
        self._remove_dispatcher: Callable[[], None] | None = None
        template = runtime.options.get(CONF_FRIENDLY_NAME_TEMPLATE, DEFAULT_FRIENDLY_NAME_TEMPLATE)
        try:
            self._vehicle_name = template.format(vin=self._vin, vin_last6=self._vin[-6:])
        except Exception:
            self._vehicle_name = DEFAULT_FRIENDLY_NAME_TEMPLATE.format(
                vin=self._vin, vin_last6=self._vin[-6:]
            )

    async def async_added_to_hass(self) -> None:
        """Register for coordinator updates."""
        self._remove_dispatcher = async_dispatcher_connect(
            self.hass, coordinator_signal(self._vin), self._handle_coordinator_update
        )

    async def async_will_remove_from_hass(self) -> None:
        """Clean up listeners."""
        if self._remove_dispatcher:
            self._remove_dispatcher()
            self._remove_dispatcher = None

    @callback
    def _handle_coordinator_update(self) -> None:
        """Handle coordinator updates."""
        self.async_write_ha_state()

    @property
    def available(self) -> bool:
        """Return whether telemetry is fresh."""
        return self._coordinator.available

    @property
    def device_info(self) -> DeviceInfo:
        """Return device metadata."""
        identifiers = self._runtime.device_identifiers.get(self._vin, {(DOMAIN, self._vin)})
        return DeviceInfo(
            identifiers=identifiers,
            manufacturer="Tesla",
            name=self._vehicle_name,
            hw_version=self._vin,
        )
