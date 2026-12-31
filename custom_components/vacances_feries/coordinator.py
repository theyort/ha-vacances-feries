"""Récupération du calendrier scolaire et calcul de l'état du jour."""

import asyncio
import logging
from datetime import date, timedelta

from aiohttp import ClientError
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .calendrier import Periode, est_en_vacances, est_ferie, lire_periodes
from .const import (
    ALSACE_MOSELLE,
    CONF_DEPARTEMENT,
    CONF_ZONE,
    DOMAIN,
    FERIE,
    VACANCES,
    ZONES,
)

_LOGGER = logging.getLogger(__name__)

API_URL = (
    "https://data.education.gouv.fr/api/explore/v2.1/catalog/datasets/"
    "fr-en-calendrier-scolaire/records"
)
VALIDITE_CACHE = timedelta(days=7)

type VacancesConfigEntry = ConfigEntry[VacancesCoordinator]


def ouvrir_cache(hass: HomeAssistant) -> Store:
    """Fichier .storage/vacances_feries : le calendrier de toutes les zones."""
    return Store(hass, 1, DOMAIN)


class VacancesCoordinator(DataUpdateCoordinator[dict[str, bool]]):
    """Donne l'état du jour, à partir du cache et, une fois par semaine, de l'API."""

    config_entry: VacancesConfigEntry

    def __init__(self, hass: HomeAssistant, entry: VacancesConfigEntry) -> None:
        """Pas d'intervalle : le recalcul est déclenché à minuit par __init__.py."""
        super().__init__(hass, _LOGGER, config_entry=entry, name=DOMAIN)
        self._cache = ouvrir_cache(hass)

    async def _async_update_data(self) -> dict[str, bool]:
        """Calcule l'état du jour."""
        configuration = self.config_entry.data
        periodes = await self._async_periodes(configuration[CONF_ZONE])
        # Absent des configurations créées avec la version 1.0.0
        departement = configuration.get(CONF_DEPARTEMENT)
        aujourdhui = dt_util.now().date()
        return {
            VACANCES: est_en_vacances(aujourdhui, periodes),
            FERIE: est_ferie(aujourdhui, departement in ALSACE_MOSELLE),
        }

    async def _async_periodes(self, zone: str) -> list[Periode]:
        """Lit les vacances de la zone en cache, renouvelé après une semaine."""
        aujourdhui = dt_util.now().date()
        cache = await self._cache.async_load()
        if cache and zone not in cache["zones"]:
            cache = None
        if cache and aujourdhui - date.fromisoformat(cache["date"]) < VALIDITE_CACHE:
            return _decoder(cache["zones"][zone])

        try:
            zones = await self._async_telecharger(aujourdhui)
            periodes = zones[zone]
        except (ClientError, TimeoutError, KeyError, TypeError, ValueError) as err:
            if not cache:
                raise UpdateFailed(
                    f"Calendrier scolaire inaccessible et aucun cache : {err!r}"
                ) from err
            _LOGGER.warning(
                "Calendrier scolaire inaccessible (%r), utilisation du cache du %s",
                err,
                cache["date"],
            )
            return _decoder(cache["zones"][zone])

        await self._cache.async_save(
            {
                "date": aujourdhui.isoformat(),
                "zones": {nom: _encoder(liste) for nom, liste in zones.items()},
            }
        )
        return periodes

    async def _async_telecharger(self, aujourdhui: date) -> dict[str, list[Periode]]:
        """Télécharge les vacances en cours et à venir de toutes les zones."""
        champs = "zones,description,population,start_date,end_date"
        liste_zones = ",".join(f'"{zone}"' for zone in ZONES)
        async with asyncio.timeout(30):
            reponse = await async_get_clientsession(self.hass).get(
                API_URL,
                params={
                    # Regroupement : sinon l'API renvoie une ligne par académie
                    "select": f"{champs},count(*) as n",
                    "group_by": champs,
                    "where": (
                        f"zones in ({liste_zones}) AND "
                        f'end_date>="{aujourdhui - timedelta(days=7)}"'
                    ),
                    "order_by": "zones,start_date",
                    "limit": "500",
                    "timezone": "Europe/Paris",
                },
            )
            reponse.raise_for_status()
            return lire_periodes(await reponse.json())


def _encoder(periodes: list[Periode]) -> list[list[str]]:
    return [[debut.isoformat(), fin.isoformat()] for debut, fin in periodes]


def _decoder(periodes: list[list[str]]) -> list[Periode]:
    return [
        (date.fromisoformat(debut), date.fromisoformat(fin)) for debut, fin in periodes
    ]
