# Vacances scolaires et jours fériés

Intégration Home Assistant qui dit simplement si l'on est en vacances scolaires et si c'est un jour férié, en France métropolitaine.

| Entité | Active quand |
| --- | --- |
| `input_boolean.vacances_scolaires` | les élèves de votre département sont en vacances |
| `input_boolean.jour_ferie` | c'est un jour férié dans votre département |

<!-- ha-marketplace:exclude-start -->
## Installation

[![Ouvrir ce dépôt dans la Marketplace de Home Assistant](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=theyort&repository=ha-vacances-feries&category=integration)

Ou à la main : **Paramètres → Marketplace → Ajouter grâce à un lien**, avec `https://github.com/theyort/ha-vacances-feries` et le type **Intégration**.
Avant Home Assistant 2026.11, ajoutez la même adresse dans HACS, comme dépôt personnalisé.
<!-- ha-marketplace:exclude-end -->

## Configuration

[![Ajouter l'intégration](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=vacances_feries)

**Paramètres → Appareils et services → Ajouter une intégration**, puis choisissez votre département. Il détermine la zone scolaire (A, B, C ou Corse) et les jours fériés. Pour en changer ensuite : menu ⋮ de l'intégration → **Reconfigurer**.

Si ces deux entrées existent déjà, elles sont conservées et simplement mises à jour : rien à supprimer, et vos automatisations continuent de fonctionner. Seules celles qui manquent sont créées.

## Fonctionnement

- L'état change à minuit. Une modification manuelle tient jusqu'au minuit suivant.
- Le jour de la reprise des cours ne compte pas comme un jour de vacances.
- Le [calendrier scolaire officiel](https://data.education.gouv.fr/explore/dataset/fr-en-calendrier-scolaire/) est téléchargé une fois par semaine. En cas de panne, le dernier calendrier enregistré est utilisé.
- Les jours fériés sont calculés sur place, sans Internet : les 11 jours légaux, plus le Vendredi saint et le 26 décembre en Moselle, dans le Bas-Rhin et dans le Haut-Rhin.
- En Alsace-Moselle, la loi ne rend le Vendredi saint férié que dans les communes qui ont un temple protestant ou une église mixte. L'intégration le considère comme férié dans tout le département.

## Publier une nouvelle version

Changez `version` dans `custom_components/vacances_feries/manifest.json` et envoyez sur `main`. Si les contrôles passent, GitHub publie la version, avec le message du commit comme notes, et Home Assistant propose la mise à jour.

## Licence

[MIT](LICENSE)
