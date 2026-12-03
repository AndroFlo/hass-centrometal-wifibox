"""Config flow for the Centrometal WiFi-Box (local) integration."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import voluptuous as vol

from homeassistant.components import mqtt
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult

from .const import (
    CONF_NAME,
    CONF_PASSWORD,
    CONF_PRODUCT,
    CONF_SERIAL,
    DEFAULT_NAME,
    DEFAULT_PRODUCT,
    DOMAIN,
)

_PASSWORD_SCHEMA = vol.Schema({vol.Required(CONF_PASSWORD): str})


class WifiboxConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle the initial setup, re-authentication and reconfiguration."""

    VERSION = 2

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        # The integration is a client of HA's MQTT broker; it needs one configured.
        if not await mqtt.async_wait_for_mqtt_client(self.hass):
            return self.async_abort(reason="mqtt_unavailable")

        errors: dict[str, str] = {}
        if user_input is not None:
            serial = user_input[CONF_SERIAL].strip()
            password = user_input[CONF_PASSWORD].strip()
            if not password:
                errors[CONF_PASSWORD] = "password_required"
            else:
                await self.async_set_unique_id(f"{DOMAIN}_{serial}")
                self._abort_if_unique_id_configured()
                user_input[CONF_SERIAL] = serial
                user_input[CONF_PASSWORD] = password
                return self.async_create_entry(
                    title=user_input.get(CONF_NAME, DEFAULT_NAME), data=user_input
                )

        schema = vol.Schema(
            {
                vol.Required(CONF_NAME, default=DEFAULT_NAME): str,
                vol.Required(CONF_SERIAL): str,
                vol.Required(CONF_PASSWORD): str,
                vol.Required(CONF_PRODUCT, default=DEFAULT_PRODUCT): str,
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)

    async def async_step_reauth(
        self, entry_data: Mapping[str, Any]
    ) -> ConfigFlowResult:
        """Entries made before 0.2.0 have no password: ask for it."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        return await self._password_step("reauth_confirm", user_input)

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        return await self._password_step("reconfigure", user_input)

    async def _password_step(
        self, step_id: str, user_input: dict[str, Any] | None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            password = user_input[CONF_PASSWORD].strip()
            if not password:
                errors[CONF_PASSWORD] = "password_required"
            else:
                entry = (
                    self._get_reauth_entry()
                    if step_id == "reauth_confirm"
                    else self._get_reconfigure_entry()
                )
                return self.async_update_reload_and_abort(
                    entry, data_updates={CONF_PASSWORD: password}
                )
        return self.async_show_form(
            step_id=step_id, data_schema=_PASSWORD_SCHEMA, errors=errors
        )
