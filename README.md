# Meal-planner pour Home Assistant

Intégration [HACS](https://hacs.xyz) qui affiche dans Home Assistant les menus planifiés dans
**Meal-planner** (application familiale de planning des repas et de liste de courses) :
menu du jour, de demain et de la semaine, et un calendrier des repas.

Lecture seule : l'intégration ne modifie rien dans Meal-planner.

## Installation

1. HACS › menu ⋮ › **Dépôts personnalisés** : ajouter `https://github.com/qtnlebrun/ha-meal-planner`,
   catégorie **Intégration**.
2. Chercher **Meal-planner** dans HACS, télécharger, puis **redémarrer Home Assistant**.
3. Paramètres › Appareils et services › **Ajouter une intégration** › Meal-planner.

Installation manuelle : copier `custom_components/meal_planner` dans le dossier `config/custom_components/`
de Home Assistant, puis redémarrer.

## Configuration

| Champ | Exemple |
|---|---|
| Adresse | `https://repas.mondomaine.fr` ou `http://192.168.1.10:8000` |
| Nom d'utilisateur / mot de passe | un compte membre de la famille |
| Vérifier le certificat HTTPS | à décocher seulement pour un certificat auto-signé |

Meal-planner n'a pas de clé d'API : l'intégration se connecte comme l'application web. **Un compte dédié
est conseillé** (par exemple « maison », créé dans la famille depuis l'écran administrateur) : ainsi,
« Déconnecter tous mes appareils » ou un changement de mot de passe sur votre compte personnel ne coupe
pas Home Assistant. Si la session est révoquée, l'intégration se reconnecte seule ; si le mot de passe a
changé, Home Assistant demande de le saisir à nouveau.

Un compte administrateur ne convient pas : il n'appartient à aucune famille et ne voit pas les menus.

**Changer d'adresse plus tard** (Meal-planner déplacé sur un NAS, nouveau nom de domaine…) : Paramètres ›
Appareils et services › Meal-planner › menu ⋮ › **Reconfigurer**. Les entités et leurs identifiants sont conservés.

**Options** (bouton « Configurer ») : heures du midi et du soir utilisées par le calendrier
(12:00 et 19:30 par défaut).

## Entités

Un appareil par famille, avec :

| Entité | État | Attributs |
|---|---|---|
| Menu du jour | « Midi : … · Soir : … » | `midi`, `soir`, `gouter`, `dessert_midi`, `dessert_soir`, `date`, `jour`, `planifie`, `details` |
| Menu de demain | idem pour demain | idem |
| Midi / Soir | plat du repas d'aujourd'hui | `plat`, `texte`, `restes_de`, `congelateur`, `dessert`, `alternatif`, `prepare` |
| Semaine | nombre de jours planifiés sur les 7 prochains | `jours` : liste des 7 jours (mêmes champs que le menu du jour) |
| Calendrier Repas | repas en cours ou prochain repas | un événement par repas, dessert et goûter en description |

Les restes s'affichent « Lasagnes (restes) », un plat du congélateur « Soupe (congélateur) ».
Sans planning pour un jour, l'état vaut « Pas de planning » ; un repas vide (✕) vaut « Rien de prévu »
et l'attribut correspondant vaut `null`.

Mise à jour toutes les 30 minutes et juste après minuit. Pour forcer : action
`homeassistant.update_entity` sur une des entités.

### Exemple de carte Markdown

```yaml
type: markdown
content: |
  **Midi** : {{ state_attr('sensor.meal_planner_famille_menu_du_jour', 'midi') or 'Rien de prévu' }}
  **Soir** : {{ state_attr('sensor.meal_planner_famille_menu_du_jour', 'soir') or 'Rien de prévu' }}
```

(Remplacer l'identifiant par celui de votre entité « Menu du jour ».)

## Développement

```bash
pip install -r requirements-test.txt
pytest
```

## Licence

MIT
