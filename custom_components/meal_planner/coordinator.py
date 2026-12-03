"""Récupération périodique des menus."""

from __future__ import annotations

import logging
from datetime import datetime

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.event import async_track_time_change
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .api import MealPlannerAuthError, MealPlannerClient, MealPlannerError
from .const import DAYS_AHEAD, DOMAIN, UPDATE_INTERVAL
from .model import Day, build_days

_LOGGER = logging.getLogger(__name__)

type MealPlannerConfigEntry = ConfigEntry[MealPlannerCoordinator]


class MealPlannerCoordinator(DataUpdateCoordinator[list[Day]]):
    """Les repas d'aujourd'hui et des 7 jours suivants (index 0 = aujourd'hui)."""

    config_entry: MealPlannerConfigEntry

    def __init__(self, hass: HomeAssistant, entry: MealPlannerConfigEntry, client: MealPlannerClient) -> None:
        super().__init__(hass, _LOGGER, config_entry=entry, name=DOMAIN, update_interval=UPDATE_INTERVAL)
        self.client = client
        self._unsub_midnight: CALLBACK_TYPE | None = None

    async def _async_update_data(self) -> list[Day]:
        today = dt_util.now().date()
        try:
            return await build_days(today, DAYS_AHEAD + 1, self.client.get_plan)
        except MealPlannerAuthError as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except MealPlannerError as err:
            raise UpdateFailed(str(err)) from err

    @callback
    def start_midnight_refresh(self) -> None:
        """Change de jour à minuit sans attendre la prochaine mise à jour."""

        async def _refresh(_now: datetime) -> None:
            await self.async_request_refresh()

        self._unsub_midnight = async_track_time_change(self.hass, _refresh, hour=0, minute=0, second=5)
        self.config_entry.async_on_unload(self._unsub_midnight)
