"""Calculs de dates."""

from datetime import date, timedelta

import holidays

from custom_components.vacances_feries.calendrier import (
    est_en_vacances,
    est_ferie,
    lire_periodes,
)


def test_jours_feries() -> None:
    """Mêmes jours que la bibliothèque « holidays », de 2008 à 2100."""
    jour = date(2008, 1, 1)
    calcules = set()
    while jour.year <= 2100:
        if est_ferie(jour):
            calcules.add(jour)
        jour += timedelta(days=1)
    assert calcules == set(holidays.France(years=range(2008, 2101)))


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
