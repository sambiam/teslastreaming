"""Tesla Fleet Telemetry integration."""

from __future__ import annotations

import logging
from datetime import timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.event import async_track_time_interval

from .const import (
    CONF_EXPIRE_AFTER,
    CONF_LINK_TO_TESLA_FLEET_DEVICES,
    CONF_VINS,
    DOMAIN,
    PLATFORMS,
)
from .coordinator import TeslaTelemetryCoordinator
from .models import RuntimeData
from .mqtt import async_setup_mqtt_subscriptions, async_unsubscribe_all

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up Tesla Fleet Telemetry from a config entry."""
    options: dict[str, Any] = {**entry.data, **entry.options}
    vins = [vin.upper() for vin in options.get(CONF_VINS, [])]

    coordinators = {
        vin: TeslaTelemetryCoordinator(hass, vin, options[CONF_EXPIRE_AFTER]) for vin in vins
    }

    runtime = RuntimeData(entry_id=entry.entry_id, coordinators=coordinators, options=options)
    for vin in vins:
        runtime.discovered_metrics[vin] = set()
        runtime.discovered_alert_current[vin] = set()
        runtime.discovered_alert_history[vin] = set()
        runtime.discovered_errors[vin] = set()
        runtime.device_identifiers[vin] = _build_device_identifiers(
            hass, vin, options.get(CONF_LINK_TO_TESLA_FLEET_DEVICES, True)
        )

    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = runtime

    await async_setup_mqtt_subscriptions(hass, entry, runtime)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    interval_seconds = max(1, min(30, options[CONF_EXPIRE_AFTER]))
    runtime.unsub_stale = async_track_time_interval(
        hass, lambda now: _check_staleness(runtime), timedelta(seconds=interval_seconds)
    )
    entry.async_on_unload(runtime.unsub_stale)
    entry.async_on_unload(entry.add_update_listener(async_reload_entry))

    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry."""
    runtime: RuntimeData = hass.data[DOMAIN].get(entry.entry_id)
    if runtime is None:
        return True

    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    async_unsubscribe_all(runtime)
    if runtime.unsub_stale:
        runtime.unsub_stale()

    hass.data[DOMAIN].pop(entry.entry_id, None)
    return unload_ok


async def async_reload_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Handle reloads triggered by options flow."""
    await hass.config_entries.async_reload(entry.entry_id)


@callback
def _check_staleness(runtime: RuntimeData) -> None:
    """Mark coordinators unavailable when stale."""
    for coordinator in runtime.coordinators.values():
        coordinator.check_expired()


def _build_device_identifiers(
    hass: HomeAssistant, vin: str, link_to_tesla_fleet: bool
) -> set[tuple[str, str]]:
    """Discover identifiers to mirror an existing Tesla device if present."""
    identifiers: set[tuple[str, str]] = {(DOMAIN, vin)}
    if not link_to_tesla_fleet:
        return identifiers

    registry = dr.async_get(hass)
    vin_upper = vin.upper()
    for device in registry.devices.values():
        if _matches_vin(device, vin_upper):
            identifiers |= set(device.identifiers)
            if device.connections:
                identifiers |= set(device.connections)
            if device.serial_number:
                identifiers.add(("serial_number", device.serial_number))
            break

    return identifiers | {(DOMAIN, vin)}


def _matches_vin(device: dr.DeviceEntry, vin_upper: str) -> bool:
    """Check whether a registry device looks like the same VIN."""
    if any(id_value.upper() == vin_upper for _, id_value in device.identifiers):
        return True
    if device.serial_number and device.serial_number.upper() == vin_upper:
        return True
    if any(conn_value.upper() == vin_upper for _, conn_value in device.connections):
        return True
    return False
