"""MQTT subscription handling for Tesla Fleet Telemetry."""

from __future__ import annotations

import json
import logging
from typing import Any, Callable

from homeassistant.components import mqtt
from homeassistant.components.mqtt.models import ReceiveMessage
from homeassistant.core import HomeAssistant
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.util import slugify

from .const import (
    CONF_DEBUG_TOPIC_DUMP,
    CONF_EXPIRE_AFTER,
    CONF_MAX_DYNAMIC_METRICS_PER_VIN,
    CONF_METRIC_ALLOWLIST,
    CONF_METRIC_BLOCKLIST,
    CONF_MQTT_TOPIC_BASE,
    CONF_VINS,
    SIGNAL_NEW_BINARY_SENSOR,
    SIGNAL_NEW_SENSOR,
)
from .models import RuntimeData

_LOGGER = logging.getLogger(__name__)


async def async_setup_mqtt_subscriptions(
    hass: HomeAssistant, entry, runtime: RuntimeData
) -> None:
    """Subscribe to telemetry topics."""
    base = runtime.options.get(CONF_MQTT_TOPIC_BASE, "").strip("/")
    if not base:
        base = ""

    prefix = f"{base}/" if base else ""
    topic_patterns = {
        "metrics": f"{prefix}+/v/+",
        "connectivity": f"{prefix}+/connectivity",
        "alerts_current": f"{prefix}+/alerts/+/current",
        "alerts_history": f"{prefix}+/alerts/+/history",
        "errors": f"{prefix}+/errors/+",
    }

    async def _subscribe(topic: str, handler: Callable[[ReceiveMessage], None]) -> None:
        unsub = await mqtt.async_subscribe(hass, topic, handler, qos=0)
        runtime.unsub_mqtt.append(unsub)
        _attach_subscribe_logger(hass, unsub, topic)

    await _subscribe(
        topic_patterns["metrics"],
        lambda msg: _handle_metric_message(hass, runtime, base, msg),
    )
    await _subscribe(
        topic_patterns["connectivity"],
        lambda msg: _handle_connectivity_message(hass, runtime, base, msg),
    )
    await _subscribe(
        topic_patterns["alerts_current"],
        lambda msg: _handle_alert_current_message(hass, runtime, base, msg),
    )
    await _subscribe(
        topic_patterns["alerts_history"],
        lambda msg: _handle_alert_history_message(hass, runtime, base, msg),
    )
    await _subscribe(
        topic_patterns["errors"],
        lambda msg: _handle_error_message(hass, runtime, base, msg),
    )


def async_unsubscribe_all(runtime: RuntimeData) -> None:
    """Unsubscribe all MQTT listeners."""
    for unsub in runtime.unsub_mqtt:
        try:
            unsub()
        except Exception:  # pragma: no cover - defensive
            _LOGGER.debug("Failed to unsubscribe MQTT callback", exc_info=True)
    runtime.unsub_mqtt.clear()


def _attach_subscribe_logger(hass: HomeAssistant, unsub: Callable[[], None], topic: str) -> None:
    """Attach logging for subscription status using MQTT helper if available."""
    on_done = getattr(mqtt, "async_on_subscribe_done", None)
    if callable(on_done):
        try:
            on_done(hass, unsub, lambda: _LOGGER.info("MQTT subscribed: %s", topic))
            return
        except Exception:  # pragma: no cover - fallback if signature mismatches
            _LOGGER.debug("Unable to attach subscribe-done logger for %s", topic, exc_info=True)
    _LOGGER.info("MQTT subscribed: %s", topic)


def _decode_payload(message: ReceiveMessage) -> Any:
    """Decode JSON payload, falling back to string."""
    payload = message.payload
    if isinstance(payload, bytes):
        payload_str = payload.decode("utf-8", "ignore")
    else:
        payload_str = str(payload)

    try:
        return json.loads(payload_str)
    except (ValueError, TypeError):
        return payload_str


def _normalize_topic(base: str, topic: str) -> list[str]:
    """Remove base prefix and split remaining topic."""
    if base:
        base_prefix = f"{base}/"
        if topic.startswith(base_prefix):
            topic = topic[len(base_prefix) :]
    return [segment for segment in topic.split("/") if segment]


def _vin_from_topic(runtime: RuntimeData, vin_candidate: str) -> str | None:
    """Return VIN if it is configured; otherwise None."""
    vin = vin_candidate.upper()
    return vin if vin in runtime.coordinators else None


def _log_topic_dump(runtime: RuntimeData, topic: str, decoded: Any) -> None:
    """Debug log for topics when enabled."""
    if runtime.options.get(CONF_DEBUG_TOPIC_DUMP, False):
        text = str(decoded)
        if len(text) > 500:
            text = f"{text[:500]}..."
        _LOGGER.debug("Telemetry topic %s payload %s", topic, text)


def _handle_metric_message(
    hass: HomeAssistant, runtime: RuntimeData, base: str, message: ReceiveMessage
) -> None:
    """Handle metric MQTT messages."""
    segments = _normalize_topic(base, message.topic)
    if len(segments) < 3 or segments[1] != "v":
        return
    vin = _vin_from_topic(runtime, segments[0])
    if vin is None:
        return
    field = "/".join(segments[2:])

    allowlist = set(runtime.options.get(CONF_METRIC_ALLOWLIST) or [])
    blocklist = set(runtime.options.get(CONF_METRIC_BLOCKLIST) or [])
    if blocklist and field in blocklist:
        return
    if allowlist and field not in allowlist:
        return

    discovered = runtime.discovered_metrics[vin]
    cap = int(runtime.options.get(CONF_MAX_DYNAMIC_METRICS_PER_VIN, 0) or 0)
    if field not in discovered and len(discovered) >= cap > 0:
        _LOGGER.warning(
            "Skipping metric %s for VIN %s: max_dynamic_metrics_per_vin=%s reached",
            field,
            vin,
            cap,
        )
        return

    decoded = _decode_payload(message)
    _log_topic_dump(runtime, message.topic, decoded)
    coordinator = runtime.coordinators[vin]
    coordinator.update_metric(field, decoded)

    if field not in discovered:
        discovered.add(field)
        async_dispatcher_send(
            hass,
            SIGNAL_NEW_SENSOR,
            runtime.entry_id,
            {"vin": vin, "field": field, "slug": slugify(f"{vin}_{field}"), "type": "metric"},
        )


def _handle_connectivity_message(
    hass: HomeAssistant, runtime: RuntimeData, base: str, message: ReceiveMessage
) -> None:
    """Handle connectivity MQTT messages."""
    segments = _normalize_topic(base, message.topic)
    if len(segments) < 2 or segments[1] != "connectivity":
        return
    vin = _vin_from_topic(runtime, segments[0])
    if vin is None:
        return

    decoded = _decode_payload(message)
    _log_topic_dump(runtime, message.topic, decoded)
    runtime.coordinators[vin].update_connectivity(decoded)

    if vin not in runtime.connectivity_seen:
        runtime.connectivity_seen.add(vin)
        async_dispatcher_send(
            hass,
            SIGNAL_NEW_BINARY_SENSOR,
            runtime.entry_id,
            {
                "vin": vin,
                "name": "connectivity",
                "slug": slugify(f"{vin}_connectivity"),
                "type": "connectivity",
            },
        )


def _handle_alert_current_message(
    hass: HomeAssistant, runtime: RuntimeData, base: str, message: ReceiveMessage
) -> None:
    """Handle current alert MQTT messages."""
    segments = _normalize_topic(base, message.topic)
    if len(segments) < 4 or segments[1] != "alerts" or segments[3] != "current":
        return
    vin = _vin_from_topic(runtime, segments[0])
    if vin is None:
        return
    alert_name = "/".join(segments[2:-1])

    decoded = _decode_payload(message)
    _log_topic_dump(runtime, message.topic, decoded)
    runtime.coordinators[vin].update_alert_current(alert_name, decoded)

    discovered = runtime.discovered_alert_current[vin]
    if alert_name not in discovered:
        discovered.add(alert_name)
        async_dispatcher_send(
            hass,
            SIGNAL_NEW_BINARY_SENSOR,
            runtime.entry_id,
            {
                "vin": vin,
                "name": alert_name,
                "slug": slugify(f"{vin}_alert_{alert_name}"),
                "type": "alert_current",
            },
        )


def _handle_alert_history_message(
    hass: HomeAssistant, runtime: RuntimeData, base: str, message: ReceiveMessage
) -> None:
    """Handle alert history MQTT messages."""
    segments = _normalize_topic(base, message.topic)
    if len(segments) < 4 or segments[1] != "alerts" or segments[3] != "history":
        return
    vin = _vin_from_topic(runtime, segments[0])
    if vin is None:
        return
    alert_name = "/".join(segments[2:-1])

    decoded = _decode_payload(message)
    _log_topic_dump(runtime, message.topic, decoded)
    runtime.coordinators[vin].update_alert_history(alert_name, decoded)

    discovered = runtime.discovered_alert_history[vin]
    if alert_name not in discovered:
        discovered.add(alert_name)
        async_dispatcher_send(
            hass,
            SIGNAL_NEW_SENSOR,
            runtime.entry_id,
            {
                "vin": vin,
                "field": alert_name,
                "slug": slugify(f"{vin}_alert_history_{alert_name}"),
                "type": "alert_history",
            },
        )


def _handle_error_message(
    hass: HomeAssistant, runtime: RuntimeData, base: str, message: ReceiveMessage
) -> None:
    """Handle error MQTT messages."""
    segments = _normalize_topic(base, message.topic)
    if len(segments) < 3 or segments[1] != "errors":
        return
    vin = _vin_from_topic(runtime, segments[0])
    if vin is None:
        return
    error_name = "/".join(segments[2:])

    decoded = _decode_payload(message)
    _log_topic_dump(runtime, message.topic, decoded)
    runtime.coordinators[vin].update_error(error_name, decoded)

    discovered = runtime.discovered_errors[vin]
    if error_name not in discovered:
        discovered.add(error_name)
        async_dispatcher_send(
            hass,
            SIGNAL_NEW_SENSOR,
            runtime.entry_id,
            {
                "vin": vin,
                "field": error_name,
                "slug": slugify(f"{vin}_error_{error_name}"),
                "type": "error",
            },
        )
