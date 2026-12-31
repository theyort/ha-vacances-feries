"""Configuration depuis l'interface : choix du département."""

from collections.abc import Mapping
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

from .const import CONF_DEPARTEMENT, CONF_ZONE, DEPARTEMENTS, DOMAIN, ENTITES

SCHEMA = vol.Schema(
    {
        vol.Required(CONF_DEPARTEMENT): SelectSelector(
            SelectSelectorConfig(
                options=[
                    SelectOptionDict(value=code, label=f"{code} - {nom}")
                    for code, (nom, _) in DEPARTEMENTS.items()
                ],
                mode=SelectSelectorMode.DROPDOWN,
                custom_value=True,  # seul moyen d'avoir la recherche dans la liste
            )
        )
    }
)


def _configuration(departement: str) -> dict[str, Any]:
    """Titre et données de l'entrée : la zone se déduit du département."""
    nom, zone = DEPARTEMENTS[departement]
    return {
        "title": f"{nom} ({zone})",
        "data": {CONF_DEPARTEMENT: departement, CONF_ZONE: zone},
    }


class VacancesFeriesConfigFlow(ConfigFlow, domain=DOMAIN):
    """Assistant de configuration."""

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Première installation."""
        existantes = self._entites_existantes()
        errors: dict[str, str] = {}
        if user_input is not None:
            if user_input[CONF_DEPARTEMENT] not in DEPARTEMENTS:
                errors[CONF_DEPARTEMENT] = "departement_inconnu"
            elif existantes:
                errors["base"] = "entites_existantes"
            else:
                return self.async_create_entry(
                    **_configuration(user_input[CONF_DEPARTEMENT])
                )
        return self.async_show_form(
            step_id="user",
            data_schema=self._schema(user_input),
            errors=errors,
            description_placeholders={"entites": ", ".join(existantes)},
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Changement de département."""
        entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            if user_input[CONF_DEPARTEMENT] in DEPARTEMENTS:
                return self.async_update_reload_and_abort(
                    entry, **_configuration(user_input[CONF_DEPARTEMENT])
                )
            errors[CONF_DEPARTEMENT] = "departement_inconnu"
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=self._schema(user_input or entry.data),
            errors=errors,
        )

    def _schema(self, valeurs: Mapping[str, Any] | None) -> vol.Schema:
        """Champ vide au départ : sinon, le premier département est présélectionné."""
        return self.add_suggested_values_to_schema(
            SCHEMA, {CONF_DEPARTEMENT: "", **(valeurs or {})}
        )

    def _entites_existantes(self) -> list[str]:
        """Entrées du même nom créées à la main, qui prendraient la place des nôtres."""
        registre = er.async_get(self.hass)
        return [
            entite
            for entite in ENTITES
            if self.hass.states.get(entite) or registre.async_get(entite)
        ]
