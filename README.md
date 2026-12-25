# Ponctuel : ce vol sera-t-il en retard ?

**Un modèle de machine learning estime le risque qu'un vol arrive avec 15 minutes de retard ou plus, et explique pourquoi.**
Deux pays, un modèle chacun : les **États-Unis** (données du ministère américain des Transports) et le **Brésil** (données de
l'ANAC, l'aviation civile brésilienne). Mis à jour chaque mois par une chaîne automatique sur GitHub Actions.

**Démo : https://flight-delay-lv0s.onrender.com** (instance gratuite : le premier chargement peut prendre une minute si elle
dormait). Documentation de l'API : https://flight-delay-lv0s.onrender.com/api/docs

> *English summary — Flight delay risk model and interactive map on the U.S. BTS On-Time Performance dataset (25 months, ~14 M flights).
> LightGBM with native categorical features, strict time-based split (train / validation month / unseen test month),
> isotonic calibration, per-prediction explanations from tree SHAP contributions. Only schedule-time features are used
> (no same-day weather, no previous-leg delay), so predictions are available days in advance. A monthly GitHub Actions
> pipeline downloads the newest BTS data, retrains, evaluates and publishes the model as a release asset; a FastAPI
> service and a React + TypeScript front end (Vite, Tailwind CSS, TanStack Query, d3-geo, Motion, French/English, dark mode)
> serve the demo. Test AUC 0.709 vs 0.650 for a carrier × hour baseline; the 10 % riskiest
> flights are late 49.8 % of the time vs 22.9 % on average. The same pipeline also covers Brazil (ANAC data, 25 months,
> ~1.6 M flights): test AUC 0.681 vs 0.604 for the baseline.*

![La carte : aéroports colorés selon leur taux de retard, routes les plus fréquentées, recherche d'un vol](docs/carte.png)

## Ce que fait le site

| Écran | Rôle |
|---|---|
| **Carte** | Un pays au choix, États-Unis ou Brésil. Les aéroports colorés selon leur taux de retard (taille : nombre de vols), les routes les plus fréquentées, et la recherche d'un vol : départ, arrivée, date, heure, compagnie. |
| **Aéroport** | Un clic sur un aéroport : son taux de retard, ses retards selon l'heure de départ, ses destinations les plus fréquentes, tracées sur la carte. |
| **Prédiction** | Le risque qu'un vol arrive avec 15 minutes de retard ou plus, les raisons qui le font monter ou baisser, et le risque à chaque heure de la journée sur la même route : un clic sur la courbe recalcule. |
| **Le modèle** | Résultats sur le mois de test, justesse des probabilités, variables les plus utiles, causes des retards, limites. |

![Prédiction d'un vol, sur ordinateur et sur téléphone](docs/prediction.png)

## Résultats

Test sur **septembre 2026** (563 591 vols jamais vus), entraînement sur septembre 2024 à juillet 2026, réglage sur août 2026.

| | AUC | PR-AUC | Brier |
|---|---|---|---|
| **Modèle LightGBM** | **0,709** | **0,403** | **0,161** |
| Règle simple : taux de retard de la compagnie à cette heure | 0,650 | 0,327 | 0,168 |
| Hasard | 0,500 | 0,229 | — |

- 22,9 % des vols du mois de test sont arrivés en retard. Parmi les **10 % de vols jugés les plus risqués, 49,8 %** l'ont été,
  plus du double.
- Les vols sont bien rangés : des 10 % jugés les moins risqués aux 10 % les plus risqués, le taux de retard réel monte de
  6 % à 50 %. Sur ce mois de test, les probabilités sont un peu trop basses, de 1 à 6 points selon le groupe : la calibration
  est réglée sur le mois précédent, et le niveau général des retards varie d'un mois à l'autre (graphique dans l'onglet
  « Le modèle »).
- Une AUC autour de 0,71 est attendue pour ce problème : la plus grande part des retards vient de la météo et d'incidents du
  jour même, qu'aucune information connue à l'avance ne peut prévoir. Le modèle classe les vols par risque ; il ne dit pas
  lequel sera en retard.

![Page « Le modèle » : résultats, justesse des probabilités, variables, causes des retards](docs/modele.png)

Ces résultats sont ceux de la première publication. Les chiffres à jour sont dans l'onglet « Le modèle » du site ; ils sont
recalculés à chaque entraînement (`metrics.json` dans la release
[`model-latest`](https://github.com/Khadimrass/flight-delay/releases/tag/model-latest)).

### Brésil

Même méthode, sur les données de l'ANAC. Test sur **octobre 2026** (66 771 vols jamais vus), 25 mois de données :

| | AUC | PR-AUC | Brier |
|---|---|---|---|
| **Modèle LightGBM** | **0,681** | **0,335** | **0,143** |
| Règle simple : taux de retard de la compagnie à cette heure | 0,604 | 0,255 | 0,148 |

- 18,6 % des vols sont arrivés en retard ; parmi les 10 % jugés les plus risqués, 42,2 %.
- Le niveau des retards change beaucoup d'un mois à l'autre au Brésil. Les probabilités sont donc réglées sur les **six**
  derniers mois, puis le modèle est réentraîné avec ces mois. Sur six mois de test (mai à octobre 2026), l'écart moyen entre
  risque annoncé et retards réels passe de 3,2 à 2,1 points. Il reste plus grand certains mois : 5,9 points en octobre 2026.

![La carte du Brésil](docs/bresil.png)

## Les données

**Bureau of Transportation Statistics, Reporting Carrier On-Time Performance** : une ligne par vol intérieur des compagnies
américaines qui déclarent leurs données (environ 600 000 vols par mois), avec l'horaire prévu, l'horaire réel, le retard,
l'annulation et la cause du retard. Données publiques, publiées avec un mois et demi environ de décalage
(entre le 15 et le 20 du mois).

- **Cible** : retard à l'arrivée de 15 minutes ou plus, la définition officielle d'un vol en retard aux États-Unis.
- Vols **déroutés** retirés (pas d'heure d'arrivée comparable). Vols **annulés** gardés pour les statistiques mais exclus de
  la cible : prédire une annulation est un autre problème.
- 25 mois : ainsi, le mois de test a déjà été vu un an plus tôt et le modèle peut apprendre la saisonnalité.

**ANAC, Voo Regular Ativo (VRA)** pour le Brésil : une ligne par vol, publiée environ quatre semaines après la fin du mois.
On garde les vols intérieurs réguliers de passagers. Différences avec les États-Unis (`flightdelay/bresil.py`) :

- Pas d'immatriculation ni de cause de retard : la variable « journée de l'avion » n'existe pas dans ce modèle.
- Toutes les heures sont à l'heure de Brasília : elles sont remises à l'heure locale de chaque aéroport.
- Les aéroports sont en code OACI (SBGR) : ils sont convertis en code IATA (GRU). Un contrôle de vitesse repère ceux dont le
  code a été réattribué, qui seraient mal placés sur la carte.

## La méthode

**Seulement des informations connues à l'avance.** Toutes les variables se calculent à partir du programme des vols, publié
des semaines avant le départ : compagnie, aéroports, heure de départ et d'arrivée, jour, mois, distance, durée prévue,
**trafic prévu** à l'aéroport dans l'heure et dans la journée, **rang du vol dans la journée de l'avion** (un retard se
propage d'un vol à l'autre : le 5ᵉ vol de la journée d'un avion est bien plus exposé que le premier), et proximité d'un jour
férié. Pas la météo du jour ni le retard du vol précédent : ils améliorent le score mais ne sont connus qu'au dernier moment.

**Découpage dans le temps, jamais au hasard.** Le dernier mois sert de test, l'avant-dernier de validation, le reste
d'entraînement (6 millions de vols tirés au hasard parmi 13,5). Un découpage aléatoire mélangerait des vols du même jour dans
l'entraînement et le test, et gonflerait les résultats.

**LightGBM** avec les compagnies et aéroports en variables catégorielles natives (plus de 360 aéroports), arrêt de
l'entraînement sur la validation, puis **calibration isotonique** sur ce même mois pour que « 30 % » veuille dire 30 %.

**Explication de chaque prédiction** par les contributions SHAP des arbres (`pred_contrib` de LightGBM), regroupées en
facteurs lisibles (« Heure de départ », « Journée de l'avion », « Trafic au départ »…).

**Référence.** Le modèle est comparé à une règle simple : le taux de retard historique de la compagnie à l'heure de départ.

## Le site

React 19 et TypeScript, construit avec Vite, servi par l'API FastAPI (une seule image Docker).

- **Tailwind CSS 4** avec des couleurs en variables CSS : mode clair et **mode sombre**, choix gardé dans le navigateur.
- **React Router** (une adresse par écran, partageable : `/aeroport/ORD`, `/prediction?from=ORD&to=LGA&…`) et
  **TanStack Query** pour les appels à l'API (cache, chargement, erreurs, ancienne valeur gardée pendant un recalcul).
- **Carte en SVG** avec d3-geo (projection Albers USA) et les frontières de us-atlas, simplifiées à 27 Ko. La carte reste
  en place quand on change d'écran ; chaque écran choisit ce qu'elle montre. Routes animées avec **Motion**, avion qui
  parcourt la route de la prédiction.
- **Français et anglais** : les textes du site et les explications renvoyées par l'API.
- **Accessibilité** : champ d'aéroport en combobox (flèches, Entrée, Échap), cibles d'au moins 44 px, aéroports
  principaux atteignables au clavier, animations coupées si le système le demande.
- **Tests** : Vitest et Testing Library (échelle de risque, recherche d'aéroport, formats, saisie au clavier, page de
  prédiction avec une API simulée). Lint avec oxlint.

![Mode sombre](docs/sombre.png)

## La chaîne automatique

```
GitHub Actions, les 17, 21, 25 et 28 du mois (pipeline.yml)
  s'arrête aussitôt si le modèle publié contient déjà le dernier mois BTS, sinon :
  télécharge les 25 derniers mois publiés par BTS  →  nettoie (Parquet)  →  entraîne et évalue
  →  publie model.txt, calibration, statistiques et mois de démo dans la release « model-latest »

Render (Dockerfile en deux étapes)
  construit le site React (Node)  →  installe l'API Python  →  copie un modèle de secours
  au démarrage (donc à chaque réveil) : prend le modèle de la release s'il est plus récent
```

La CI (`ci.yml`) vérifie l'API (ruff, pytest) et le site (oxlint, TypeScript, Vitest, construction) à chaque push. Les tests
de l'API tournent sur des **données factices au format BTS** (`flightdelay/synthetic.py`), où les retards suivent des
règles connues que le modèle doit retrouver.

## API

| Méthode | Route | Rôle |
|---|---|---|
| GET | `/api/meta` | Mois utilisés, compagnies, aéroports, résultats |
| GET | `/api/map` | Aéroports (coordonnées, vols, taux de retard) et routes les plus fréquentées du mois de test |
| GET | `/api/airports/ORD` | Un aéroport : retards selon l'heure, destinations les plus fréquentes |
| GET | `/api/flights?date=2026-09-15&origin=ORD&dest=LGA` | Vols réels du mois de test (filtres : compagnie, numéro, départ, arrivée) |
| GET | `/api/flights/{id}` | Risque, facteurs et ce qui s'est passé pour un vol réel |
| GET | `/api/flights/random?late=true` | Un vol réel au hasard |
| POST | `/api/predict` | Vol futur : `{"carrier":"UA","origin":"ORD","dest":"LGA","date":"2027-01-02","dep_time":"18:30","lang":"fr"}`. Renvoie aussi le risque à chaque heure de la journée sur la route. |
| GET | `/api/stats` | Statistiques du mois de test et métriques détaillées |

Documentation interactive : `/api/docs`.

## Lancer en local

```bash
pip install -e ".[api,pipeline,dev]"
python -m flightdelay.download --months 25 --out data/clean   # 14 M de vols, environ 4 min sur GitHub Actions
python -m flightdelay.train --data data/clean --out artifacts   # environ 2 min sur GitHub Actions (16 Go de RAM)
ARTIFACTS_DIR=artifacts uvicorn api.main:app --reload            # API sur http://localhost:8000
pytest -q

cd frontend
npm install
npm run dev     # site sur http://localhost:5173, les appels /api passent à l'API ci-dessus
npm test
```

## Structure

```
flightdelay/
├── data.py         lecture des fichiers BTS, nettoyage, cible
├── download.py     téléchargement des derniers mois publiés
├── features.py     variables : heure, trafic prévu, journée de l'avion, jours fériés
├── train.py        entraînement, calibration, évaluation, artefacts
├── model.py        prédiction, explication, données de la carte et des aéroports (utilisé par l'API)
├── airports.csv    coordonnées des aéroports (OpenFlights)
└── synthetic.py    données factices au format BTS pour les tests
api/main.py         API FastAPI, qui sert aussi le site construit
frontend/src/
├── pages/          Carte, Aéroport, Prédiction, Le modèle
├── components/     carte SVG, recherche, graphiques, en-tête
└── lib/            appels à l'API, traductions, échelle de risque, formats
tests/              pytest
```

## Limites

- Vols intérieurs américains uniquement : c'est la seule base publique qui donne l'heure réelle de chaque vol. En Europe ou
  en Turquie, seules des moyennes sont publiées.
- La prédiction d'un vol futur remplace le trafic et la journée de l'avion par leurs valeurs habituelles pour cette route,
  ce jour de la semaine et cette heure.
- Les causes affichées sont celles déclarées par les compagnies à BTS.

Coordonnées des aéroports : [OpenFlights](https://openflights.org/data.html) (licence ODbL). Frontières : us-atlas
(U.S. Census Bureau).
