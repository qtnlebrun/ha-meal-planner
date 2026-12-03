"""Client de l'API JSON de Meal-planner.

L'application n'a pas de clé d'API : on se connecte comme le navigateur
(POST /api/auth/login), puis le cookie de session signé accompagne chaque requête.
Une session révoquée (401) déclenche une seule nouvelle connexion.
"""

from __future__ import annotations

import asyncio
from datetime import date
from typing import Any

import aiohttp

REQUEST_TIMEOUT = aiohttp.ClientTimeout(total=20)


class MealPlannerError(Exception):
    """Erreur générale (serveur injoignable, réponse inattendue)."""


class MealPlannerAuthError(MealPlannerError):
    """Identifiants refusés, ou compte qui n'appartient à aucune famille."""


class MealPlannerRateLimited(MealPlannerError):
    """Trop de tentatives de connexion : le serveur bloque 15 minutes."""


class MealPlannerClient:
    """Accès en lecture aux plannings d'une famille."""

    def __init__(self, session: aiohttp.ClientSession, url: str, username: str, password: str) -> None:
        self._session = session
        self._base = url.rstrip("/")
        self._username = username
        self._password = password
        self._logged_in = False
        self._lock = asyncio.Lock()

    @property
    def base_url(self) -> str:
        return self._base

    async def login(self) -> dict[str, Any]:
        """Ouvre la session. Retourne {"user", "group"} (voir /api/auth/me)."""
        try:
            async with self._session.post(
                f"{self._base}/api/auth/login",
                json={"username": self._username, "password": self._password},
                timeout=REQUEST_TIMEOUT,
            ) as resp:
                if resp.status == 401:
                    raise MealPlannerAuthError("Nom d'utilisateur ou mot de passe incorrect.")
                if resp.status == 429:
                    raise MealPlannerRateLimited("Trop de tentatives de connexion.")
                if resp.status != 200:
                    raise MealPlannerError(f"Connexion refusée (HTTP {resp.status}).")
                data = await resp.json(content_type=None)
        except (aiohttp.ClientError, asyncio.TimeoutError, ValueError) as err:
            raise MealPlannerError(f"Meal-planner injoignable : {err}") from err
        if not isinstance(data, dict) or not data.get("user"):
            raise MealPlannerError("Réponse de connexion inattendue : est-ce bien Meal-planner ?")
        if data["user"].get("is_admin") or not data.get("group"):
            raise MealPlannerAuthError("Ce compte n'appartient à aucune famille (compte administrateur ?).")
        self._logged_in = True
        return data

    async def _get(self, path: str) -> tuple[int, Any]:
        async with self._lock:
            if not self._logged_in:
                await self.login()
        for attempt in (1, 2):
            try:
                async with self._session.get(f"{self._base}{path}", timeout=REQUEST_TIMEOUT) as resp:
                    if resp.status == 401 and attempt == 1:
                        async with self._lock:  # session révoquée ou expirée : une reconnexion
                            await self.login()
                        continue
                    if resp.status == 401:
                        raise MealPlannerAuthError("Session refusée par Meal-planner.")
                    body = await resp.json(content_type=None) if resp.status != 204 else None
                    return resp.status, body
            except (aiohttp.ClientError, asyncio.TimeoutError, ValueError) as err:
                raise MealPlannerError(f"Meal-planner injoignable : {err}") from err
        raise MealPlannerError("Échec de la requête.")  # pragma: no cover

    async def get_plan(self, day: date) -> dict[str, Any] | None:
        """Planning qui contient `day` ; None s'il n'y en a pas."""
        status, body = await self._get(f"/api/plans/{day.isoformat()}")
        if status == 404:
            return None
        if status != 200 or not isinstance(body, dict):
            raise MealPlannerError(f"Planning illisible (HTTP {status}).")
        return body
