"""Les deux input_boolean : créés s'ils n'existent pas, sinon simplement pilotés."""

from typing import Any

from homeassistant.components.input_boolean import DOMAIN as INPUT_BOOLEAN
from homeassistant.const import (
    ATTR_ENTITY_ID,
    SERVICE_TURN_OFF,
    SERVICE_TURN_ON,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.entity import ToggleEntity
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, FERIE, VACANCES
from .coordinator import VacancesConfigEntry, VacancesCoordinator

# Identifiant -> (nom, icône)
ENTITES = {
    VACANCES: ("Vacances scolaires", "mdi:beach"),
    FERIE: ("Jour férié", "mdi:calendar-star"),
}


async def async_setup_entry(
    hass: HomeAssistant,
    entry: VacancesConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Crée les entrées manquantes et pilote celles qui sont déjà en place."""
    coordinator = entry.runtime_data
    existantes = [cle for cle in ENTITES if _existe_ailleurs(hass, cle)]
    async_add_entities(
        JourInputBoolean(coordinator, cle, *ENTITES[cle])
        for cle in ENTITES
        if cle not in existantes
    )

    @callback
    def _piloter() -> None:
        for cle in existantes:
            hass.async_create_task(
                hass.services.async_call(
                    INPUT_BOOLEAN,
                    SERVICE_TURN_ON if coordinator.data[cle] else SERVICE_TURN_OFF,
                    {ATTR_ENTITY_ID: f"{INPUT_BOOLEAN}.{cle}"},
                )
            )

    entry.async_on_unload(coordinator.async_add_listener(_piloter))
    _piloter()


def _existe_ailleurs(hass: HomeAssistant, cle: str) -> bool:
    """Indique si l'entrée existe sans venir de cette intégration."""
    entity_id = f"{INPUT_BOOLEAN}.{cle}"
    if enregistree := er.async_get(hass).async_get(entity_id):
        return enregistree.platform != DOMAIN
    return hass.states.get(entity_id) is not None


class JourInputBoolean(CoordinatorEntity[VacancesCoordinator], ToggleEntity):
    """État du jour. Un changement manuel reste en place jusqu'au prochain minuit."""

    def __init__(
        self, coordinator: VacancesCoordinator, cle: str, nom: str, icone: str
    ) -> None:
        """Initialise l'entité avec l'état déjà calculé."""
        super().__init__(coordinator)
        self._cle = cle
        self._attr_unique_id = f"{DOMAIN}_{cle}"
        self._attr_name = nom
        self._attr_icon = icone
        self._attr_is_on = coordinator.data[cle]
        self.entity_id = f"{INPUT_BOOLEAN}.{cle}"

    @callback
    def _handle_coordinator_update(self) -> None:
        """Reprend l'état calculé."""
        if self.coordinator.last_update_success:
            self._attr_is_on = self.coordinator.data[self._cle]
        super()._handle_coordinator_update()

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Force l'état à « on »."""
        self._attr_is_on = True
        self.async_write_ha_state()

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Force l'état à « off »."""
        self._attr_is_on = False
        self.async_write_ha_state()
