"""Config flow for Tesla Fleet Telemetry."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.data_entry_flow import FlowResult
from homeassistant.helpers.selector import (
    BooleanSelector,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    TextSelector,
    TextSelectorConfig,
)

from .const import (
    CONF_DEBUG_TOPIC_DUMP,
    CONF_EXPIRE_AFTER,
    CONF_FRIENDLY_NAME_TEMPLATE,
    CONF_LINK_TO_TESLA_FLEET_DEVICES,
    CONF_MAX_DYNAMIC_METRICS_PER_VIN,
    CONF_METRIC_ALLOWLIST,
    CONF_METRIC_BLOCKLIST,
    CONF_MQTT_TOPIC_BASE,
    CONF_VINS,
    DEFAULT_DEBUG_TOPIC_DUMP,
    DEFAULT_EXPIRE_AFTER,
    DEFAULT_FRIENDLY_NAME_TEMPLATE,
    DEFAULT_LINK_TO_TESLA_FLEET_DEVICES,
    DEFAULT_MAX_DYNAMIC_METRICS_PER_VIN,
    DEFAULT_TOPIC_BASE,
    DOMAIN,
)


@dataclass
class FlowValidationError(Exception):
    """Flow validation error with reason code."""

    reason: str


def _normalize_str_list(value: Any) -> List[str]:
    """Normalize comma or newline separated text to a list."""
    if isinstance(value, list):
        items = value
    elif isinstance(value, str):
        items = value.replace("\n", ",").split(",")
    else:
        items = []
    return [item.strip() for item in items if item and item.strip()]


def _normalize_user_input(user_input: Dict[str, Any]) -> Dict[str, Any]:
    """Normalize user provided values."""
    vins = [vin.upper() for vin in _normalize_str_list(user_input.get(CONF_VINS))]
    if not vins:
        raise FlowValidationError("vins_required")

    expire_after = int(user_input.get(CONF_EXPIRE_AFTER, DEFAULT_EXPIRE_AFTER))
    if expire_after <= 0:
        raise FlowValidationError("expire_after_invalid")

    max_metrics = int(
        user_input.get(CONF_MAX_DYNAMIC_METRICS_PER_VIN, DEFAULT_MAX_DYNAMIC_METRICS_PER_VIN)
    )
    if max_metrics <= 0:
        raise FlowValidationError("max_metrics_invalid")

    data = {
        CONF_MQTT_TOPIC_BASE: (user_input.get(CONF_MQTT_TOPIC_BASE) or DEFAULT_TOPIC_BASE).strip(
            "/"
        ),
        CONF_VINS: vins,
        CONF_FRIENDLY_NAME_TEMPLATE: user_input.get(
            CONF_FRIENDLY_NAME_TEMPLATE, DEFAULT_FRIENDLY_NAME_TEMPLATE
        ),
        CONF_EXPIRE_AFTER: expire_after,
        CONF_METRIC_ALLOWLIST: _normalize_str_list(user_input.get(CONF_METRIC_ALLOWLIST)),
        CONF_METRIC_BLOCKLIST: _normalize_str_list(user_input.get(CONF_METRIC_BLOCKLIST)),
        CONF_MAX_DYNAMIC_METRICS_PER_VIN: max_metrics,
        CONF_LINK_TO_TESLA_FLEET_DEVICES: bool(
            user_input.get(CONF_LINK_TO_TESLA_FLEET_DEVICES, DEFAULT_LINK_TO_TESLA_FLEET_DEVICES)
        ),
        CONF_DEBUG_TOPIC_DUMP: bool(user_input.get(CONF_DEBUG_TOPIC_DUMP, DEFAULT_DEBUG_TOPIC_DUMP)),
    }
    return data


class TeslaFleetTelemetryConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Tesla Fleet Telemetry."""

    VERSION = 1

    @staticmethod
    def async_get_options_flow(config_entry: config_entries.ConfigEntry) -> config_entries.OptionsFlow:
        """Get the options flow handler."""
        return TeslaFleetTelemetryOptionsFlowHandler(config_entry)

    async def async_step_user(self, user_input: Dict[str, Any] | None = None) -> FlowResult:
        """Handle the initial step."""
        errors: Dict[str, str] = {}
        if user_input is not None:
            try:
                data = _normalize_user_input(user_input)
            except FlowValidationError as err:
                errors["base"] = err.reason
            else:
                return self.async_create_entry(title="Tesla Fleet Telemetry", data=data)

        return self.async_show_form(
            step_id="user",
            data_schema=self._schema(user_input),
            errors=errors,
        )

    def _schema(self, user_input: Dict[str, Any] | None) -> vol.Schema:
        """Build the config schema."""
        user_input = user_input or {}
        return vol.Schema(
            {
                vol.Required(
                    CONF_MQTT_TOPIC_BASE, default=user_input.get(CONF_MQTT_TOPIC_BASE, DEFAULT_TOPIC_BASE)
                ): TextSelector(TextSelectorConfig(multiline=False)),
                vol.Required(CONF_VINS, default=user_input.get(CONF_VINS, "")): TextSelector(
                    TextSelectorConfig(multiline=True)
                ),
                vol.Optional(
                    CONF_FRIENDLY_NAME_TEMPLATE,
                    default=user_input.get(CONF_FRIENDLY_NAME_TEMPLATE, DEFAULT_FRIENDLY_NAME_TEMPLATE),
                ): TextSelector(TextSelectorConfig(multiline=False)),
                vol.Optional(
                    CONF_EXPIRE_AFTER, default=user_input.get(CONF_EXPIRE_AFTER, DEFAULT_EXPIRE_AFTER)
                ): NumberSelector(NumberSelectorConfig(mode=NumberSelectorMode.BOX, min=1)),
                vol.Optional(
                    CONF_METRIC_ALLOWLIST, default=user_input.get(CONF_METRIC_ALLOWLIST, "")
                ): TextSelector(TextSelectorConfig(multiline=True)),
                vol.Optional(
                    CONF_METRIC_BLOCKLIST, default=user_input.get(CONF_METRIC_BLOCKLIST, "")
                ): TextSelector(TextSelectorConfig(multiline=True)),
                vol.Optional(
                    CONF_MAX_DYNAMIC_METRICS_PER_VIN,
                    default=user_input.get(CONF_MAX_DYNAMIC_METRICS_PER_VIN, DEFAULT_MAX_DYNAMIC_METRICS_PER_VIN),
                ): NumberSelector(
                    NumberSelectorConfig(mode=NumberSelectorMode.BOX, min=1)
                ),
                vol.Optional(
                    CONF_LINK_TO_TESLA_FLEET_DEVICES,
                    default=user_input.get(
                        CONF_LINK_TO_TESLA_FLEET_DEVICES, DEFAULT_LINK_TO_TESLA_FLEET_DEVICES
                    ),
                ): BooleanSelector(),
                vol.Optional(
                    CONF_DEBUG_TOPIC_DUMP,
                    default=user_input.get(CONF_DEBUG_TOPIC_DUMP, DEFAULT_DEBUG_TOPIC_DUMP),
                ): BooleanSelector(),
            }
        )

    async def async_step_import(self, user_input: Dict[str, Any]) -> FlowResult:
        """Handle import from YAML (legacy)."""
        return await self.async_step_user(user_input)


class TeslaFleetTelemetryOptionsFlowHandler(config_entries.OptionsFlow):
    """Handle options for Tesla Fleet Telemetry."""

    def __init__(self, config_entry: config_entries.ConfigEntry) -> None:
        """Initialize options flow."""
        self.config_entry = config_entry

    async def async_step_init(self, user_input: Dict[str, Any] | None = None) -> FlowResult:
        """Manage the options step."""
        errors: Dict[str, str] = {}
        current = {**self.config_entry.data, **self.config_entry.options}

        if user_input is not None:
            try:
                normalized = _normalize_user_input(user_input)
            except FlowValidationError as err:
                errors["base"] = err.reason
            else:
                return self.async_create_entry(title="", data=normalized)

        return self.async_show_form(
            step_id="init",
            data_schema=TeslaFleetTelemetryConfigFlow._schema(self, current),
            errors=errors,
        )


def register_options_flow() -> None:
    """Helper for mypy; options flow is registered via ConfigFlow."""
    return
