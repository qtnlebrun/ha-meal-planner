"""Configuration depuis l'interface : adresse, identifiants, heures des repas."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import voluptuous as vol
from yarl import URL

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.const import CONF_PASSWORD, CONF_URL, CONF_USERNAME, CONF_VERIFY_SSL
from homeassistant.core import callback
from homeassistant.helpers import selector

from . import create_client
from .api import MealPlannerAuthError, MealPlannerError, MealPlannerRateLimited
from .const import CONF_DINNER_TIME, CONF_LUNCH_TIME, DEFAULT_DINNER_TIME, DEFAULT_LUNCH_TIME, DOMAIN

PLACEHOLDERS = {"url_example": "https://repas.mondomaine.fr, http://192.168.1.10:8000"}

USER_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_URL): selector.TextSelector(selector.TextSelectorConfig(type=selector.TextSelectorType.URL)),
        vol.Required(CONF_USERNAME): str,
        vol.Required(CONF_PASSWORD): selector.TextSelector(
            selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD)
        ),
        vol.Optional(CONF_VERIFY_SSL, default=True): bool,
    }
)


def _normalize_url(value: str) -> str:
    url = value.strip().rstrip("/")
    if "://" not in url:
        url = f"http://{url}"
    URL(url)  # lève ValueError si l'adresse est inutilisable
    return url


class MealPlannerConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def _try_login(self, data: dict[str, Any]) -> tuple[dict[str, str], dict[str, Any] | None]:
        errors: dict[str, str] = {}
        try:
            data[CONF_URL] = _normalize_url(data[CONF_URL])
        except ValueError:
            return {CONF_URL: "invalid_url"}, None
        try:
            me = await create_client(self.hass, data).login()
        except MealPlannerAuthError:
            errors["base"] = "invalid_auth"
        except MealPlannerRateLimited:
            errors["base"] = "rate_limited"
        except MealPlannerError:
            errors["base"] = "cannot_connect"
        else:
            return errors, me
        return errors, None

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            errors, me = await self._try_login(dict(user_input))
            if me is not None:
                url = _normalize_url(user_input[CONF_URL])
                await self.async_set_unique_id(f"{URL(url).host}:{me['group']['id']}")
                self._abort_if_unique_id_configured()
                return self.async_create_entry(
                    title=f"Meal-planner · {me['group']['name']}",
                    data={**user_input, CONF_URL: url},
                )
        return self.async_show_form(
            step_id="user", data_schema=self.add_suggested_values_to_schema(USER_SCHEMA, user_input), errors=errors,
            description_placeholders=PLACEHOLDERS,
        )

    async def async_step_reconfigure(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Changer l'adresse (ou les identifiants) d'une famille déjà configurée."""
        entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            errors, me = await self._try_login(dict(user_input))
            if me is not None:
                url = _normalize_url(user_input[CONF_URL])
                if entry.unique_id and entry.unique_id.rsplit(":", 1)[-1] != str(me["group"]["id"]):
                    return self.async_abort(reason="wrong_family")
                return self.async_update_reload_and_abort(
                    entry, unique_id=f"{URL(url).host}:{me['group']['id']}", data_updates={**user_input, CONF_URL: url}
                )
        suggested = user_input or {k: v for k, v in entry.data.items() if k != CONF_PASSWORD}
        return self.async_show_form(
            step_id="reconfigure", data_schema=self.add_suggested_values_to_schema(USER_SCHEMA, suggested), errors=errors,
            description_placeholders=PLACEHOLDERS,
        )

    async def async_step_reauth(self, entry_data: Mapping[str, Any]) -> ConfigFlowResult:
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        entry = self._get_reauth_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            data = {**entry.data, **user_input}
            errors, me = await self._try_login(data)
            if me is not None:
                return self.async_update_reload_and_abort(entry, data=data)
        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_USERNAME, default=entry.data[CONF_USERNAME]): str,
                    vol.Required(CONF_PASSWORD): selector.TextSelector(
                        selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD)
                    ),
                }
            ),
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry) -> OptionsFlow:
        return MealPlannerOptionsFlow()


class MealPlannerOptionsFlow(OptionsFlow):
    """Heures des repas, pour le calendrier."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(data=user_input)
        options = self.config_entry.options
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_LUNCH_TIME, default=options.get(CONF_LUNCH_TIME, DEFAULT_LUNCH_TIME)):
                        selector.TimeSelector(),
                    vol.Required(CONF_DINNER_TIME, default=options.get(CONF_DINNER_TIME, DEFAULT_DINNER_TIME)):
                        selector.TimeSelector(),
                }
            ),
        )
