"""Calculs de dates, sans dépendance à Home Assistant."""

from datetime import date, timedelta

type Periode = tuple[date, date]  # premier et dernier jour, tous deux inclus

FERIES_FIXES = {
    (1, 1),
    (5, 1),
    (5, 8),
    (7, 14),
    (8, 15),
    (11, 1),
    (11, 11),
    (12, 25),
}
# Jours après Pâques : lundi de Pâques, jeudi de l'Ascension, lundi de Pentecôte
FERIES_MOBILES = {1, 39, 50}


def paques(annee: int) -> date:
    """Dimanche de Pâques (calendrier grégorien, algorithme de Meeus)."""
    a = annee % 19
    b, c = divmod(annee, 100)
    d, e = divmod(b, 4)
    g = (8 * b + 13) // 25
    h = (19 * a + b - d - g + 15) % 30
    i, k = divmod(c, 4)
    m = (32 + 2 * e + 2 * i - h - k) % 7
    n = (a + 11 * h + 22 * m) // 451
    mois, jour = divmod(h + m - 7 * n + 114, 31)
    return date(annee, mois, jour + 1)


def est_ferie(jour: date, alsace_moselle: bool) -> bool:
    """Indique si le jour est férié : 11 jours en métropole, 13 en Alsace-Moselle."""
    date_fixe = (jour.month, jour.day)
    apres_paques = (jour - paques(jour.year)).days
    if date_fixe in FERIES_FIXES or apres_paques in FERIES_MOBILES:
        return True
    # Droit local : Saint-Étienne et Vendredi saint
    return alsace_moselle and (date_fixe == (12, 26) or apres_paques == -2)


def lire_periodes(reponse: dict) -> dict[str, list[Periode]]:
    """Extrait les vacances des élèves, par zone, de la réponse de l'API.

    La date de fin publiée est le jour de la reprise des cours : elle ne fait
    donc pas partie des vacances. Seule exception, les périodes d'un seul jour
    (pont de l'Ascension 2027), où le début et la fin sont identiques.
    """
    zones: dict[str, list[Periode]] = {}
    for ligne in reponse["results"]:
        if ligne["population"] == "Enseignants":
            continue
        debut = date.fromisoformat(ligne["start_date"][:10])
        reprise = date.fromisoformat(ligne["end_date"][:10])
        dernier_jour = max(debut, reprise - timedelta(days=1))
        zones.setdefault(ligne["zones"], []).append((debut, dernier_jour))
    return zones


def est_en_vacances(jour: date, periodes: list[Periode]) -> bool:
    """Indique si le jour tombe dans l'une des périodes de vacances."""
    return any(debut <= jour <= fin for debut, fin in periodes)
