"""Parcours complet dans Home Assistant."""

import logging

import pytest
from homeassistant.config_entries import (
    SOURCE_RECONFIGURE,
    SOURCE_USER,
    ConfigEntryState,
)
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import entity_registry as er
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import async_fire_time_changed

from custom_components.vacances_feries.const import DOMAIN
from custom_components.vacances_feries.coordinator import API_URL

VACANCES = "input_boolean.vacances_scolaires"
FERIE = "input_boolean.jour_ferie"


@pytest.fixture(autouse=True)
async def _soir_du_30_decembre(hass: HomeAssistant, freezer) -> None:
    await hass.config.async_set_time_zone("Europe/Paris")
    freezer.move_to("2026-12-30 19:00:00+01:00")


async def installer(hass: HomeAssistant, zone: str = "Zone C") -> dict:
    """Ajoute l'intégration comme depuis l'interface."""
    await async_setup_component(hass, "input_boolean", {})
    flux = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    resultat = await hass.config_entries.flow.async_configure(
        flux["flow_id"], {"zone": zone}
    )
    await hass.async_block_till_done()
    return resultat


async def aller_a(hass: HomeAssistant, freezer, moment: str) -> None:
    """Avance l'horloge."""
    freezer.move_to(moment)
    async_fire_time_changed(hass, dt_util.utcnow())
    await hass.async_block_till_done(wait_background_tasks=True)


def etats(hass: HomeAssistant) -> tuple[str, str]:
    """États (vacances, férié)."""
    return hass.states.get(VACANCES).state, hass.states.get(FERIE).state


async def test_minuit_et_forcage(
    hass: HomeAssistant, freezer, aioclient_mock, reponse_api: dict
) -> None:
    """L'état change à minuit ; un changement manuel tient jusque-là."""
    aioclient_mock.get(API_URL, json=reponse_api)
    await installer(hass)
    assert etats(hass) == ("on", "off")

    await hass.services.async_call(
        "input_boolean", "toggle", {"entity_id": [VACANCES, FERIE]}, blocking=True
    )
    await aller_a(hass, freezer, "2026-12-30 23:59:58+01:00")
    assert etats(hass) == ("off", "on")

    await aller_a(hass, freezer, "2026-12-31 00:00:00+01:00")
    assert etats(hass) == ("on", "off")
    await aller_a(hass, freezer, "2027-01-01 00:00:00+01:00")
    assert etats(hass) == ("on", "on")
    await aller_a(hass, freezer, "2027-01-04 00:00:00+01:00")
    assert etats(hass) == ("off", "off")
    assert aioclient_mock.call_count == 1


@pytest.mark.parametrize("panne", [{"status": 503}, {"json": {"results": []}}])
async def test_cache_en_cas_de_panne(
    hass: HomeAssistant, freezer, aioclient_mock, reponse_api: dict, panne: dict
) -> None:
    """Le dernier calendrier enregistré sert de secours, même après un redémarrage."""
    aioclient_mock.get(API_URL, json=reponse_api)
    await installer(hass)
    aioclient_mock.clear_requests()
    aioclient_mock.get(API_URL, **panne)

    await aller_a(hass, freezer, "2027-02-06 00:00:00+01:00")
    assert aioclient_mock.call_count == 1
    assert etats(hass) == ("on", "off")

    entree = hass.config_entries.async_entries(DOMAIN)[0]
    assert await hass.config_entries.async_reload(entree.entry_id)
    assert etats(hass) == ("on", "off")


async def test_premiere_installation_sans_reseau(
    hass: HomeAssistant, freezer, aioclient_mock, reponse_api: dict
) -> None:
    """Sans cache ni API, Home Assistant réessaie tout seul."""
    aioclient_mock.get(API_URL, exc=TimeoutError())
    await installer(hass)
    entree = hass.config_entries.async_entries(DOMAIN)[0]
    assert entree.state is ConfigEntryState.SETUP_RETRY

    aioclient_mock.clear_requests()
    aioclient_mock.get(API_URL, json=reponse_api)
    await aller_a(hass, freezer, "2026-12-30 19:02:00+01:00")
    assert etats(hass) == ("on", "off")


async def test_entrees_deja_presentes(
    hass: HomeAssistant, aioclient_mock, hass_storage, reponse_api: dict
) -> None:
    """Les anciennes entrées doivent être supprimées avant l'installation."""
    aioclient_mock.get(API_URL, json=reponse_api)
    hass_storage["input_boolean"] = {
        "version": 1,
        "data": {"items": [{"id": "jour_ferie", "name": "Jour férié"}]},
    }
    resultat = await installer(hass)
    assert resultat["errors"] == {"base": "entites_existantes"}

    er.async_get(hass).async_remove(FERIE)
    await hass.async_block_till_done()
    resultat = await hass.config_entries.flow.async_configure(
        resultat["flow_id"], {"zone": "Zone C"}
    )
    await hass.async_block_till_done()
    assert resultat["type"] is FlowResultType.CREATE_ENTRY
    assert etats(hass) == ("on", "off")


async def test_changement_de_zone_et_suppression(
    hass: HomeAssistant,
    freezer,
    aioclient_mock,
    hass_storage,
    reponse_api: dict,
    caplog,
) -> None:
    """Le 7 février 2027, la zone C est en vacances, pas la zone A."""
    aioclient_mock.get(API_URL, json=reponse_api)
    await installer(hass)
    await aller_a(hass, freezer, "2027-02-07 00:00:00+01:00")
    assert etats(hass) == ("on", "off")

    entree = hass.config_entries.async_entries(DOMAIN)[0]
    flux = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_RECONFIGURE, "entry_id": entree.entry_id}
    )
    await hass.config_entries.flow.async_configure(flux["flow_id"], {"zone": "Zone A"})
    await hass.async_block_till_done()
    assert etats(hass) == ("off", "off")

    await hass.config_entries.async_remove(entree.entry_id)
    await hass.async_block_till_done()
    assert hass.states.get(VACANCES) is None
    assert DOMAIN not in hass_storage
    assert not [r for r in caplog.records if r.levelno >= logging.ERROR]
