"""Capteurs : menu du jour, midi, soir, demain, semaine."""

from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import MealPlannerConfigEntry, MealPlannerCoordinator
from .entity import MealPlannerEntity
from .model import Day

NOTHING = "Rien de prévu"
NO_PLAN = "Pas de planning"


async def async_setup_entry(
    hass: HomeAssistant, entry: MealPlannerConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    coordinator = entry.runtime_data
    async_add_entities(
        [
            DayMenuSensor(coordinator, "menu_du_jour", 0),
            DayMenuSensor(coordinator, "menu_de_demain", 1),
            MealSensor(coordinator, "midi", "midi"),
            MealSensor(coordinator, "soir", "soir"),
            WeekSensor(coordinator),
        ]
    )


def _day_attributes(day: Day) -> dict[str, Any]:
    data = day.as_dict()
    return {
        "date": data["date"],
        "jour": data["jour"],
        "planifie": data["planifie"],
        "midi": data["midi"],
        "soir": data["soir"],
        "gouter": data["gouter"],
        "dessert_midi": day.meal("midi").dessert,
        "dessert_soir": day.meal("soir").dessert,
        "details": data["details"],
    }


class DayMenuSensor(MealPlannerEntity, SensorEntity):
    """Les deux repas d'un jour. Attributs `midi` et `soir` : ceux que lit la carte du dashboard."""

    _attr_icon = "mdi:silverware-fork-knife"

    def __init__(self, coordinator: MealPlannerCoordinator, key: str, offset: int) -> None:
        super().__init__(coordinator, key)
        self._offset = offset

    @property
    def _day(self) -> Day | None:
        data = self.coordinator.data or []
        return data[self._offset] if len(data) > self._offset else None

    @property
    def native_value(self) -> str | None:
        day = self._day
        if day is None:
            return None
        if not day.planned:
            return NO_PLAN
        midi, soir = day.meal("midi").label, day.meal("soir").label
        return f"Midi : {midi or NOTHING} · Soir : {soir or NOTHING}"[:255]

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        return _day_attributes(self._day) if self._day else None


class MealSensor(MealPlannerEntity, SensorEntity):
    """Un repas d'aujourd'hui (midi ou soir)."""

    def __init__(self, coordinator: MealPlannerCoordinator, key: str, meal: str) -> None:
        super().__init__(coordinator, key)
        self._meal = meal
        self._attr_icon = "mdi:weather-sunny" if meal == "midi" else "mdi:weather-night"

    @property
    def native_value(self) -> str | None:
        if not self.coordinator.data:
            return None
        day = self.coordinator.data[0]
        if not day.planned:
            return NO_PLAN
        return (day.meal(self._meal).label or NOTHING)[:255]

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        if not self.coordinator.data:
            return None
        day = self.coordinator.data[0]
        return {"date": day.day.isoformat(), **day.meal(self._meal).as_dict()}


class WeekSensor(MealPlannerEntity, SensorEntity):
    """Les 7 prochains jours (aujourd'hui compris) dans l'attribut `jours`. État : jours planifiés."""

    _attr_icon = "mdi:calendar-week"
    _attr_native_unit_of_measurement = "jours"

    def __init__(self, coordinator: MealPlannerCoordinator) -> None:
        super().__init__(coordinator, "semaine")

    @property
    def native_value(self) -> int | None:
        if not self.coordinator.data:
            return None
        return sum(1 for d in self.coordinator.data[:7] if d.planned)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        if not self.coordinator.data:
            return None
        return {"jours": [d.as_dict() for d in self.coordinator.data[:7]]}
