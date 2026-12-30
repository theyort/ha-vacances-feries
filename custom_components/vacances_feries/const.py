"""Constantes de l'intégration Vacances scolaires et jours fériés."""

DOMAIN = "vacances_feries"

CONF_ZONE = "zone"

# Valeur envoyée à l'API -> libellé affiché dans l'interface
ZONES = {
    "Zone A": (
        "Zone A : Besançon, Bordeaux, Clermont-Ferrand, Dijon, Grenoble, "
        "Limoges, Lyon, Poitiers"
    ),
    "Zone B": (
        "Zone B : Aix-Marseille, Amiens, Lille, Nancy-Metz, Nantes, Nice, "
        "Normandie, Orléans-Tours, Reims, Rennes, Strasbourg"
    ),
    "Zone C": "Zone C : Créteil, Montpellier, Paris, Toulouse, Versailles",
}

VACANCES = "vacances_scolaires"
FERIE = "jour_ferie"
ENTITES = (f"input_boolean.{VACANCES}", f"input_boolean.{FERIE}")
