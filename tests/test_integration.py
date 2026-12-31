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
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
)

from custom_components.vacances_feries.const import DOMAIN
from custom_components.vacances_feries.coordinator import API_URL

VACANCES = "input_boolean.vacances_scolaires"
FERIE = "input_boolean.jour_ferie"


@pytest.fixture(autouse=True)
async def _soir_du_30_decembre(hass: HomeAssistant, freezer) -> None:
    await hass.config.async_set_time_zone("Europe/Paris")
    freezer.move_to("2026-12-30 19:00:00+01:00")


async def installer(hass: HomeAssistant, departement: str = "92") -> dict:
    """Ajoute l'intégration comme depuis l'interface."""
    await async_setup_component(hass, "input_boolean", {})
    flux = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    resultat = await hass.config_entries.flow.async_configure(
        flux["flow_id"], {"departement": departement}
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


@pytest.mark.parametrize(
    ("departement", "titre", "ferie"),
    [("67", "Bas-Rhin (Zone B)", "on"), ("54", "Meurthe-et-Moselle (Zone B)", "off")],
)
async def test_alsace_moselle(
    hass: HomeAssistant,
    freezer,
    aioclient_mock,
    reponse_api: dict,
    departement: str,
    titre: str,
    ferie: str,
) -> None:
    """Vendredi saint et 26 décembre : fériés seulement en Alsace-Moselle."""
    aioclient_mock.get(API_URL, json=reponse_api)
    resultat = await installer(hass, departement)
    assert resultat["title"] == titre
    assert resultat["data"] == {"departement": departement, "zone": "Zone B"}

    for jour in ("2027-03-26", "2027-12-26"):
        await aller_a(hass, freezer, f"{jour} 00:00:00+01:00")
        assert hass.states.get(FERIE).state == ferie


@pytest.mark.parametrize("saisie", ["", "Rhin"])
async def test_departement_inconnu(hass: HomeAssistant, saisie: str) -> None:
    """Une saisie hors de la liste est refusée."""
    resultat = await installer(hass, saisie)
    assert resultat["errors"] == {"departement": "departement_inconnu"}


async def test_mise_a_jour_depuis_la_1_0_0(
    hass: HomeAssistant, aioclient_mock, hass_storage, reponse_api: dict
) -> None:
    """Une configuration avec la zone seule reste valable, puis se complète."""
    aioclient_mock.get(API_URL, json=reponse_api)
    hass_storage[DOMAIN] = {
        "version": 1,
        "data": {
            "date": "2026-12-30",
            "zones": {"Zone C": [["2026-12-19", "2027-01-03"]]},
        },
    }
    entree = MockConfigEntry(domain=DOMAIN, data={"zone": "Zone C"})
    entree.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entree.entry_id)
    assert etats(hass) == ("on", "off")
    assert aioclient_mock.call_count == 0

    flux = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_RECONFIGURE, "entry_id": entree.entry_id}
    )
    await hass.config_entries.flow.async_configure(
        flux["flow_id"], {"departement": "68"}
    )
    await hass.async_block_till_done()
    assert entree.title == "Haut-Rhin (Zone B)"
    assert etats(hass) == ("on", "off")
    assert aioclient_mock.call_count == 1  # zone absente du cache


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


async def test_entree_deja_presente(
    hass: HomeAssistant, freezer, aioclient_mock, hass_storage, reponse_api: dict
) -> None:
    """Une entrée existante est conservée et pilotée ; seule l'autre est créée."""
    aioclient_mock.get(API_URL, json=reponse_api)
    hass_storage["input_boolean"] = {
        "version": 1,
        "data": {
            "items": [{"id": "jour_ferie", "name": "Jour férié", "initial": True}]
        },
    }
    resultat = await installer(hass)
    assert resultat["type"] is FlowResultType.CREATE_ENTRY
    assert etats(hass) == ("on", "off")
    assert len(hass.states.async_all("input_boolean")) == 2
    registre = er.async_get(hass)
    assert registre.async_get(VACANCES).platform == DOMAIN
    assert registre.async_get(FERIE).platform == "input_boolean"

    # Un changement manuel tient aussi jusqu'à minuit
    await hass.services.async_call(
        "input_boolean", "turn_on", {"entity_id": FERIE}, blocking=True
    )
    await aller_a(hass, freezer, "2026-12-30 23:59:58+01:00")
    assert etats(hass) == ("on", "on")
    await aller_a(hass, freezer, "2026-12-31 00:00:00+01:00")
    assert etats(hass) == ("on", "off")
    await aller_a(hass, freezer, "2027-01-01 00:00:00+01:00")
    assert etats(hass) == ("on", "on")

    # Retirer l'intégration ne supprime que ce qu'elle a créé
    entree = resultat["result"]
    await hass.config_entries.async_remove(entree.entry_id)
    await hass.async_block_till_done()
    assert hass.states.get(VACANCES) is None
    assert hass.states.get(FERIE).state == "on"


async def test_changement_de_departement_et_suppression(
    hass: HomeAssistant,
    freezer,
    aioclient_mock,
    hass_storage,
    reponse_api: dict,
    caplog,
) -> None:
    """Le 7 février 2027, les Hauts-de-Seine sont en vacances, pas le Rhône."""
    aioclient_mock.get(API_URL, json=reponse_api)
    await installer(hass)
    await aller_a(hass, freezer, "2027-02-07 00:00:00+01:00")
    assert etats(hass) == ("on", "off")

    entree = hass.config_entries.async_entries(DOMAIN)[0]
    flux = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_RECONFIGURE, "entry_id": entree.entry_id}
    )
    await hass.config_entries.flow.async_configure(
        flux["flow_id"], {"departement": "69"}
    )
    await hass.async_block_till_done()
    assert etats(hass) == ("off", "off")

    await hass.config_entries.async_remove(entree.entry_id)
    await hass.async_block_till_done()
    assert hass.states.get(VACANCES) is None
    assert DOMAIN not in hass_storage
    assert not [r for r in caplog.records if r.levelno >= logging.ERROR]
