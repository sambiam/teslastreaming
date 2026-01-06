"""Constants for the Tesla Fleet Telemetry integration."""

from __future__ import annotations

from homeassistant.const import Platform

DOMAIN = "tesla_fleet_telemetry"

CONF_MQTT_TOPIC_BASE = "mqtt_topic_base"
CONF_VINS = "vins"
CONF_FRIENDLY_NAME_TEMPLATE = "friendly_name_template"
CONF_EXPIRE_AFTER = "expire_after_seconds"
CONF_METRIC_ALLOWLIST = "metric_allowlist"
CONF_METRIC_BLOCKLIST = "metric_blocklist"
CONF_MAX_DYNAMIC_METRICS_PER_VIN = "max_dynamic_metrics_per_vin"
CONF_LINK_TO_TESLA_FLEET_DEVICES = "link_to_tesla_fleet_devices"
CONF_DEBUG_TOPIC_DUMP = "debug_topic_dump"

DEFAULT_TOPIC_BASE = "telemetry"
DEFAULT_FRIENDLY_NAME_TEMPLATE = "Tesla {vin_last6}"
DEFAULT_EXPIRE_AFTER = 180
DEFAULT_MAX_DYNAMIC_METRICS_PER_VIN = 200
DEFAULT_LINK_TO_TESLA_FLEET_DEVICES = True
DEFAULT_DEBUG_TOPIC_DUMP = False

PLATFORMS = [Platform.SENSOR, Platform.BINARY_SENSOR]

SIGNAL_NEW_SENSOR = f"{DOMAIN}_new_sensor"
SIGNAL_NEW_BINARY_SENSOR = f"{DOMAIN}_new_binary_sensor"


def coordinator_signal(vin: str) -> str:
    """Return dispatcher signal for coordinator updates."""
    return f"{DOMAIN}_coordinator_updated_{vin}"
