"""Tests de l'intégration Meal-planner (serveur simulé)."""

from datetime import date, timedelta

import pytest
from freezegun.api import FrozenDateTimeFactory

from homeassistant import config_entries
from homeassistant.const import CONF_PASSWORD, CONF_URL, CONF_USERNAME, CONF_VERIFY_SSL
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.meal_planner.const import DOMAIN
from custom_components.meal_planner.model import build_days

URL = "http://meals.local:8000"
ME = {"user": {"id": 3, "username": "maison", "is_admin": False},
      "group": {"id": 1, "name": "Famille Test", "members": [], "week_start_day": 0}}
TODAY = date(2026, 12, 3)  # jeudi
WEEK = date(2026, 11, 30)  # lundi


def _slot(day, meal, name=None, **kw):
    return {"day": day, "meal": meal, "recipe_name": name, "leftover_of": None, "dessert_name": None,
            "alternative": None, "freezer_id": None, "done": False, "superseded": False, **kw}


def _plan(start: date, names: dict, **kw):
    slots = [_slot(d, m, names.get((d, m))) for d in range(7) for m in ("midi", "soir")]
    return {"week_start": start.isoformat(), "slots": slots, "snacks": [], **kw}


PLAN = _plan(WEEK, {(3, "midi"): "Lasagnes", (3, "soir"): "Soupe", (4, "midi"): "Gratin"})
PLAN["slots"][7]["leftover_of"] = {"day": 3, "meal": "midi"}  # jeudi soir
PLAN["slots"][7]["recipe_name"] = "Lasagnes"
PLAN["slots"][6]["dessert_name"] = "Tarte"
PLAN["snacks"] = [{"day": 3, "recipe_name": "Crêpes"}]


def _mock_server(aioclient_mock: AiohttpClientMocker, login_status=200):
    aioclient_mock.post(f"{URL}/api/auth/login", status=login_status, json=ME if login_status == 200 else {"error": "x"})
    for i in range(8):
        d = TODAY + timedelta(days=i)
        if d < WEEK + timedelta(days=7):
            aioclient_mock.get(f"{URL}/api/plans/{d.isoformat()}", json=PLAN)
        else:
            aioclient_mock.get(f"{URL}/api/plans/{d.isoformat()}", status=404, json={"error": "Planning introuvable."})


async def test_build_days_uses_few_requests():
    calls = []

    async def fetch(day):
        calls.append(day)
        return PLAN if day < WEEK + timedelta(days=7) else None

    days = await build_days(TODAY, 8, fetch)
    assert [d.planned for d in days] == [True] * 4 + [False] * 4
    assert days[0].meal("soir").label == "Lasagnes (restes)"
    assert days[0].meal("soir").leftover_of == "jeudi midi"
    assert days[0].snack == "Crêpes"
    assert len(calls) == 1 + 4  # un planning pour jeudi→dimanche, puis un appel par jour sans planning


async def test_superseded_day_uses_newer_plan():
    old = _plan(WEEK, {(4, "midi"): "Ancien"})
    for s in old["slots"]:
        if s["day"] >= 4:
            s["superseded"] = True
    new = _plan(date(2026, 12, 4), {(0, "midi"): "Nouveau"})

    async def fetch(day):
        return new if day >= date(2026, 12, 4) else old

    days = await build_days(TODAY, 2, fetch)
    assert days[1].meal("midi").recipe == "Nouveau"


async def test_config_flow(hass: HomeAssistant, aioclient_mock: AiohttpClientMocker):
    _mock_server(aioclient_mock)
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_URL: "meals.local:8000/", CONF_USERNAME: "maison", CONF_PASSWORD: "secret",
                            CONF_VERIFY_SSL: True})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Meal-planner · Famille Test"
    assert result["data"][CONF_URL] == URL


async def test_config_flow_bad_password(hass: HomeAssistant, aioclient_mock: AiohttpClientMocker):
    _mock_server(aioclient_mock, login_status=401)
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_URL: URL, CONF_USERNAME: "maison", CONF_PASSWORD: "faux"})
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "invalid_auth"}


@pytest.mark.freeze_time("2026-12-03 08:00:00+01:00")
async def test_entities(hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, freezer: FrozenDateTimeFactory):
    await hass.config.async_set_time_zone("Europe/Paris")
    _mock_server(aioclient_mock)
    entry = MockConfigEntry(domain=DOMAIN, unique_id="meals.local:1", title="Meal-planner · Famille Test",
                            data={CONF_URL: URL, CONF_USERNAME: "maison", CONF_PASSWORD: "secret", CONF_VERIFY_SSL: True})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    registry = er.async_get(hass)

    def state(key):
        domain = "calendar" if key == "repas" else "sensor"
        entity_id = registry.async_get_entity_id(domain, DOMAIN, f"meals.local:1_{key}")
        return hass.states.get(entity_id)

    menu = state("menu_du_jour")
    assert menu.attributes["midi"] == "Lasagnes"
    assert menu.attributes["soir"] == "Lasagnes (restes)"
    assert menu.attributes["dessert_midi"] == "Tarte"
    assert menu.attributes["gouter"] == "Crêpes"
    assert menu.state == "Midi : Lasagnes · Soir : Lasagnes (restes)"
    tomorrow = state("menu_de_demain")
    assert tomorrow.attributes["midi"] == "Gratin" and tomorrow.attributes["soir"] is None
    week = state("semaine")
    assert week.state == "4"
    assert len(week.attributes["jours"]) == 7
    midi = state("midi")
    assert midi.state == "Lasagnes"
    cal = state("repas")
    assert cal.attributes["message"] == "Midi : Lasagnes"


async def test_reconfigure_changes_address(hass: HomeAssistant, aioclient_mock: AiohttpClientMocker):
    new_url = "https://repas.example.fr"
    aioclient_mock.post(f"{new_url}/api/auth/login", json=ME)
    aioclient_mock.get(f"{new_url}/api/plans/2026-12-03", status=404, json={})
    entry = MockConfigEntry(domain=DOMAIN, unique_id="meals.local:1", title="Meal-planner · Famille Test",
                            data={CONF_URL: URL, CONF_USERNAME: "maison", CONF_PASSWORD: "secret", CONF_VERIFY_SSL: True})
    entry.add_to_hass(hass)
    result = await entry.start_reconfigure_flow(hass)
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_URL: new_url + "/", CONF_USERNAME: "maison", CONF_PASSWORD: "secret",
                            CONF_VERIFY_SSL: True})
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reconfigure_successful"
    assert entry.data[CONF_URL] == new_url
    assert entry.unique_id == "repas.example.fr:1"
