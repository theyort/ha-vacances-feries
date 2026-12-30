"""Vacances scolaires et jours fériés, sous forme de deux input_boolean."""

from datetime import datetime

from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_component import DATA_INSTANCES
from homeassistant.helpers.event import async_track_time_change

from .coordinator import VacancesConfigEntry, VacancesCoordinator, ouvrir_cache


async def async_setup_entry(hass: HomeAssistant, entry: VacancesConfigEntry) -> bool:
    """Crée les deux entités et programme leur recalcul chaque jour à minuit."""
    coordinator = VacancesCoordinator(hass, entry)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator

    # Home Assistant ne transmet pas les entrées de configuration au domaine
    # input_boolean (async_forward_entry_setups n'y fonctionne pas) : on s'adresse
    # donc directement à son EntityComponent, comme le font light, switch, etc.
    if not await hass.data[DATA_INSTANCES]["input_boolean"].async_setup_entry(entry):
        return False

    async def _minuit(_maintenant: datetime) -> None:
        await coordinator.async_refresh()

    entry.async_on_unload(
        async_track_time_change(hass, _minuit, hour=0, minute=0, second=0)
    )
    return True


async def async_unload_entry(hass: HomeAssistant, entry: VacancesConfigEntry) -> bool:
    """Retire les deux entités."""
    return await hass.data[DATA_INSTANCES]["input_boolean"].async_unload_entry(entry)


async def async_remove_entry(hass: HomeAssistant, entry: VacancesConfigEntry) -> None:
    """Supprime le cache avec l'intégration."""
    await ouvrir_cache(hass).async_remove()
