"""Calculs de dates."""

from collections import Counter
from datetime import date, timedelta

import holidays
import pytest

from custom_components.vacances_feries.calendrier import (
    est_en_vacances,
    est_ferie,
    lire_periodes,
)
from custom_components.vacances_feries.const import ALSACE_MOSELLE, DEPARTEMENTS, ZONES


@pytest.mark.parametrize(
    ("alsace_moselle", "subdivision"), [(False, None), (True, "57"), (True, "6AE")]
)
def test_jours_feries(alsace_moselle: bool, subdivision: str | None) -> None:
    """Mêmes jours que la bibliothèque « holidays », de 2008 à 2100."""
    jour = date(2008, 1, 1)
    calcules = set()
    while jour.year <= 2100:
        if est_ferie(jour, alsace_moselle):
            calcules.add(jour)
        jour += timedelta(days=1)
    attendus = holidays.France(subdiv=subdivision, years=range(2008, 2101))
    assert calcules == set(attendus)


def test_departements() -> None:
    """Les 96 départements de métropole, chacun dans une zone connue."""
    assert Counter(zone for _, zone in DEPARTEMENTS.values()) == {
        "Zone A": 32,
        "Zone B": 41,
        "Zone C": 21,
        "Corse": 2,
    }
    assert {zone for _, zone in DEPARTEMENTS.values()} == set(ZONES)
    assert {DEPARTEMENTS[code] for code in ALSACE_MOSELLE} == {
        ("Moselle", "Zone B"),
        ("Bas-Rhin", "Zone B"),
        ("Haut-Rhin", "Zone B"),
    }


def test_vacances(reponse_api: dict) -> None:
    """Premier jour, dernier jour, reprise, pont d'un jour, dates des enseignants."""
    periodes = lire_periodes(reponse_api)["Zone C"]
    attendus = {
        date(2026, 12, 18): False,
        date(2026, 12, 19): True,
        date(2027, 1, 3): True,
        date(2027, 1, 4): False,  # reprise
        date(2027, 5, 6): False,
        date(2027, 5, 7): True,  # pont de l'Ascension : un seul jour
        date(2027, 5, 8): False,
        date(2027, 9, 1): True,  # rentrée des enseignants, pas des élèves
        date(2027, 9, 2): False,
    }
    assert {jour: est_en_vacances(jour, periodes) for jour in attendus} == attendus
