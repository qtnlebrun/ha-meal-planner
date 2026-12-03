"""Mise en forme des plannings Meal-planner, jour par jour (logique pure, sans Home Assistant)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Any, Awaitable, Callable

from .const import MEALS, WEEKDAYS


@dataclass
class Meal:
    """Un repas (midi ou soir) d'un jour."""

    meal: str
    recipe: str | None = None
    leftover_of: str | None = None  # « lundi midi » : restes du plat cuisiné ce jour-là
    from_freezer: bool = False
    dessert: str | None = None
    alternative: str | None = None
    done: bool = False

    @property
    def label(self) -> str | None:
        """Texte affiché : « Lasagnes », « Lasagnes (restes) », « Soupe ❄️ »… ; None = pas de repas."""
        if not self.recipe:
            return None
        text = self.recipe
        if self.leftover_of:
            text += " (restes)"
        elif self.from_freezer:
            text += " (congélateur)"
        return text

    def as_dict(self) -> dict[str, Any]:
        return {
            "plat": self.recipe,
            "texte": self.label,
            "restes_de": self.leftover_of,
            "congelateur": self.from_freezer,
            "dessert": self.dessert,
            "alternatif": self.alternative,
            "prepare": self.done,
        }


@dataclass
class Day:
    """Les repas d'un jour ; `planned` faux quand aucun planning ne couvre ce jour."""

    day: date
    planned: bool = False
    meals: dict[str, Meal] = field(default_factory=dict)
    snack: str | None = None

    def meal(self, name: str) -> Meal:
        return self.meals.get(name) or Meal(name)

    def as_dict(self) -> dict[str, Any]:
        return {
            "date": self.day.isoformat(),
            "jour": WEEKDAYS[self.day.weekday()],
            "planifie": self.planned,
            "midi": self.meal("midi").label,
            "soir": self.meal("soir").label,
            "gouter": self.snack,
            "details": {m: self.meal(m).as_dict() for m in MEALS},
        }


def _day_from_plan(plan: dict[str, Any], day: date) -> Day | None:
    """Jour `day` lu dans `plan`, ou None si ce planning ne le couvre pas (ou plus)."""
    start = date.fromisoformat(plan["week_start"])
    index = (day - start).days
    if not 0 <= index < 7:
        return None
    slots = [s for s in plan.get("slots", []) if s.get("day") == index]
    if any(s.get("superseded") for s in slots):
        return None  # jour repris par un planning plus récent
    result = Day(day, planned=True)
    for s in slots:
        if s.get("meal") not in MEALS:
            continue
        leftover = s.get("leftover_of")
        alt = s.get("alternative") or {}
        result.meals[s["meal"]] = Meal(
            meal=s["meal"],
            recipe=s.get("recipe_name"),
            leftover_of=(f"{WEEKDAYS[(start + timedelta(days=leftover['day'])).weekday()]} {leftover['meal']}"
                         if leftover else None),
            from_freezer=bool(s.get("freezer_id")),
            dessert=s.get("dessert_name"),
            alternative=alt.get("recipe_name"),
            done=bool(s.get("done")),
        )
    for snack in plan.get("snacks", []):
        if snack.get("day") == index:
            result.snack = snack.get("recipe_name")
    return result


async def build_days(
    first: date, count: int, fetch: Callable[[date], Awaitable[dict[str, Any] | None]]
) -> list[Day]:
    """Les `count` jours à partir de `first`, en demandant le moins de plannings possible."""
    plans: list[dict[str, Any]] = []
    days: list[Day] = []
    for offset in range(count):
        day = first + timedelta(days=offset)
        found = next((d for p in plans if (d := _day_from_plan(p, day)) is not None), None)
        if found is None:
            plan = await fetch(day)
            if plan is not None:
                plans.append(plan)
                found = _day_from_plan(plan, day)
        days.append(found or Day(day))
    return days
