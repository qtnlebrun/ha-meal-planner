"""Intégration Meal-planner : menus du jour et de la semaine dans Home Assistant."""

from __future__ import annotations

from aiohttp import CookieJar

from homeassistant.const import CONF_PASSWORD, CONF_URL, CONF_USERNAME, CONF_VERIFY_SSL, Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_create_clientsession

from .api import MealPlannerClient
from .coordinator import MealPlannerConfigEntry, MealPlannerCoordinator

PLATFORMS = [Platform.CALENDAR, Platform.SENSOR]


def create_client(hass: HomeAssistant, data: dict) -> MealPlannerClient:
    """Client avec sa propre session HTTP : le cookie de connexion lui appartient.

    CookieJar(unsafe=True) garde le cookie même quand l'adresse est une IP (http://192.168.1.10:8000).
    """
    session = async_create_clientsession(
        hass, verify_ssl=data.get(CONF_VERIFY_SSL, True), cookie_jar=CookieJar(unsafe=True)
    )
    return MealPlannerClient(session, data[CONF_URL], data[CONF_USERNAME], data[CONF_PASSWORD])


async def async_setup_entry(hass: HomeAssistant, entry: MealPlannerConfigEntry) -> bool:
    coordinator = MealPlannerCoordinator(hass, entry, create_client(hass, dict(entry.data)))
    await coordinator.async_config_entry_first_refresh()
    coordinator.start_midnight_refresh()
    entry.runtime_data = coordinator
    entry.async_on_unload(entry.add_update_listener(_async_reload))
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def _async_reload(hass: HomeAssistant, entry: MealPlannerConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: MealPlannerConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
