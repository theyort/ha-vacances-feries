"""Les deux input_boolean de l'intégration."""

from typing import Any

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity import ToggleEntity
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, FERIE, VACANCES
from .coordinator import VacancesConfigEntry, VacancesCoordinator


async def async_setup_entry(
    hass: HomeAssistant,
    entry: VacancesConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Crée les deux entités."""
    async_add_entities(
        [
            JourInputBoolean(
                entry.runtime_data, VACANCES, "Vacances scolaires", "mdi:beach"
            ),
            JourInputBoolean(
                entry.runtime_data, FERIE, "Jour férié", "mdi:calendar-star"
            ),
        ]
    )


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
        self.entity_id = f"input_boolean.{cle}"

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
