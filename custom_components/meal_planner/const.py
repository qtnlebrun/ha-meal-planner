"""Constantes de l'intégration Meal-planner."""

from __future__ import annotations

from datetime import time, timedelta

DOMAIN = "meal_planner"

CONF_LUNCH_TIME = "lunch_time"
CONF_DINNER_TIME = "dinner_time"

DEFAULT_LUNCH_TIME = "12:00"
DEFAULT_DINNER_TIME = "19:30"
MEAL_DURATION = timedelta(hours=1)

UPDATE_INTERVAL = timedelta(minutes=30)
DAYS_AHEAD = 7  # aujourd'hui + 7 jours (semaine glissante et lendemain)

MEALS = ("midi", "soir")
MEAL_LABELS = {"midi": "Midi", "soir": "Soir"}
WEEKDAYS = ("lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche")


def parse_time(value: str, default: str) -> time:
    """« 12:00 » -> time(12, 0) ; valeur invalide -> valeur par défaut."""
    try:
        hours, minutes = (int(x) for x in str(value).split(":")[:2])
        return time(hours, minutes)
    except (TypeError, ValueError):
        hours, minutes = (int(x) for x in default.split(":"))
        return time(hours, minutes)
