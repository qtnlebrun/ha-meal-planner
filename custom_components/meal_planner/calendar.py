"""Calendrier « Repas » : un événement par repas prévu (midi et soir)."""

from __future__ import annotations

from datetime import datetime

from homeassistant.components.calendar import CalendarEntity, CalendarEvent
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from .const import (
    CONF_DINNER_TIME,
    CONF_LUNCH_TIME,
    DEFAULT_DINNER_TIME,
    DEFAULT_LUNCH_TIME,
    MEAL_DURATION,
    MEAL_LABELS,
    MEALS,
    parse_time,
)
from .coordinator import MealPlannerConfigEntry, MealPlannerCoordinator
from .entity import MealPlannerEntity


async def async_setup_entry(
    hass: HomeAssistant, entry: MealPlannerConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    async_add_entities([MealCalendar(entry.runtime_data)])


class MealCalendar(MealPlannerEntity, CalendarEntity):
    _attr_icon = "mdi:food"

    def __init__(self, coordinator: MealPlannerCoordinator) -> None:
        super().__init__(coordinator, "repas")

    def _events(self) -> list[CalendarEvent]:
        options = self.coordinator.config_entry.options
        times = {
            "midi": parse_time(options.get(CONF_LUNCH_TIME, DEFAULT_LUNCH_TIME), DEFAULT_LUNCH_TIME),
            "soir": parse_time(options.get(CONF_DINNER_TIME, DEFAULT_DINNER_TIME), DEFAULT_DINNER_TIME),
        }
        tz = dt_util.get_default_time_zone()
        events = []
        for day in self.coordinator.data or []:
            for name in MEALS:
                meal = day.meal(name)
                if not meal.label:
                    continue
                start = datetime.combine(day.day, times[name], tzinfo=tz)
                extra = [f"Dessert : {meal.dessert}" if meal.dessert else None,
                         f"Repas alternatif : {meal.alternative}" if meal.alternative else None,
                         f"Restes du {meal.leftover_of}" if meal.leftover_of else None,
                         f"Goûter : {day.snack}" if name == "midi" and day.snack else None]
                events.append(
                    CalendarEvent(
                        start=start,
                        end=start + MEAL_DURATION,
                        summary=f"{MEAL_LABELS[name]} : {meal.label}",
                        description="\n".join(x for x in extra if x) or None,
                        uid=f"{day.day.isoformat()}-{name}",
                    )
                )
        return events

    @property
    def event(self) -> CalendarEvent | None:
        """Repas en cours ou prochain repas."""
        now = dt_util.now()
        return next((e for e in self._events() if e.end > now), None)

    async def async_get_events(self, hass: HomeAssistant, start_date: datetime, end_date: datetime) -> list[CalendarEvent]:
        return [e for e in self._events() if e.end > start_date and e.start < end_date]
