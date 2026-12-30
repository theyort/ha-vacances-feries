"""Configuration depuis l'interface : choix de la zone scolaire."""

from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.selector import (
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
)

from .const import CONF_ZONE, DOMAIN, ENTITES, ZONES

SCHEMA = vol.Schema(
    {
        vol.Required(CONF_ZONE): SelectSelector(
            SelectSelectorConfig(
                options=[
                    SelectOptionDict(value=zone, label=libelle)
                    for zone, libelle in ZONES.items()
                ],
                mode=SelectSelectorMode.LIST,
            )
        )
    }
)


def _titre(zone: str) -> str:
    return f"Vacances et jours fériés ({zone})"


class VacancesFeriesConfigFlow(ConfigFlow, domain=DOMAIN):
    """Assistant de configuration."""

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Première installation."""
        existantes = self._entites_existantes()
        errors: dict[str, str] = {}
        if user_input is not None:
            if not existantes:
                zone = user_input[CONF_ZONE]
                return self.async_create_entry(title=_titre(zone), data=user_input)
            errors["base"] = "entites_existantes"
        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(SCHEMA, user_input),
            errors=errors,
            description_placeholders={"entites": ", ".join(existantes)},
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Changement de zone."""
        entry = self._get_reconfigure_entry()
        if user_input is not None:
            return self.async_update_reload_and_abort(
                entry, title=_titre(user_input[CONF_ZONE]), data=user_input
            )
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=self.add_suggested_values_to_schema(SCHEMA, entry.data),
        )

    def _entites_existantes(self) -> list[str]:
        """Entrées du même nom créées à la main, qui prendraient la place des nôtres."""
        registre = er.async_get(self.hass)
        return [
            entite
            for entite in ENTITES
            if self.hass.states.get(entite) or registre.async_get(entite)
        ]
