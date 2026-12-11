# Ce vol sera-t-il en retard ?

**Un modèle de machine learning estime le risque qu'un vol arrive avec 15 minutes de retard ou plus, et explique pourquoi.**
Entraîné sur deux ans de vols intérieurs américains (données publiques du ministère américain des Transports), mis à jour
chaque mois par une chaîne automatique sur GitHub Actions.

**Démo : https://flight-delay-lv0s.onrender.com** (instance gratuite : le premier chargement peut prendre une minute si elle
dormait). Documentation de l'API : https://flight-delay-lv0s.onrender.com/api/docs

> *English summary — Flight delay risk model on the U.S. BTS On-Time Performance dataset (25 months, ~14 M flights).
> LightGBM with native categorical features, strict time-based split (train / validation month / unseen test month),
> isotonic calibration, per-prediction explanations from tree SHAP contributions. Only schedule-time features are used
> (no same-day weather, no previous-leg delay), so predictions are available days in advance. A monthly GitHub Actions
> pipeline downloads the newest BTS data, retrains, evaluates and publishes the model as a release asset; a FastAPI
> service and a static front end serve the demo. Test AUC 0.709 vs 0.650 for a carrier × hour baseline; the 10 % riskiest
> flights are late 49.8 % of the time vs 22.9 % on average.*

![Démo : un vol réel avec son risque, ses facteurs et ce qui s'est passé ; à droite, un vol imaginé](docs/demo.png)

## Ce que fait le projet

| Mode | Rôle |
|---|---|
| **Un vrai vol** | Choisis un vol du mois de test, que le modèle n'a jamais vu : risque de retard, facteurs qui le font monter ou descendre, puis ce qui s'est réellement passé (retard à l'arrivée, causes déclarées par la compagnie). |
| **Imaginer un vol** | Compagnie, route, date et heure : le modèle estime le risque d'un vol futur. |
| **Le modèle** | Résultats sur le mois de test, justesse des probabilités, retards selon l'heure, variables les plus utiles, causes des retards, limites. |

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

![Onglet « Le modèle » : résultats, justesse des probabilités, retards selon l'heure](docs/modele.png)

Les chiffres sont recalculés à chaque entraînement (`metrics.json` dans la release
[`model-latest`](https://github.com/Khadimrass/flight-delay/releases/tag/model-latest)).

## Les données

**Bureau of Transportation Statistics, Reporting Carrier On-Time Performance** : une ligne par vol intérieur des compagnies
américaines qui déclarent leurs données (environ 600 000 vols par mois), avec l'horaire prévu, l'horaire réel, le retard,
l'annulation et la cause du retard. Données publiques, publiées avec deux à trois mois de décalage.

- **Cible** : retard à l'arrivée de 15 minutes ou plus, la définition officielle d'un vol en retard aux États-Unis.
- Vols **déroutés** retirés (pas d'heure d'arrivée comparable). Vols **annulés** gardés pour les statistiques mais exclus de
  la cible : prédire une annulation est un autre problème.
- 25 mois : ainsi, le mois de test a déjà été vu un an plus tôt et le modèle peut apprendre la saisonnalité.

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

## La chaîne automatique

```
GitHub Actions, chaque mois (pipeline.yml)
  télécharge les 25 derniers mois publiés par BTS  →  nettoie (Parquet)  →  entraîne et évalue
  →  publie model.txt, calibration, statistiques et mois de démo dans la release « model-latest »
  →  redéploie la démo (hook Render, facultatif)

Render (Dockerfile)
  télécharge les artefacts de la release à la construction  →  API FastAPI + page statique
```

La CI (`ci.yml`) lance ruff et les tests à chaque push. Les tests tournent sur des **données factices au format BTS**
(`flightdelay/synthetic.py`), où les retards suivent des règles connues que le modèle doit retrouver.

## API

| Méthode | Route | Rôle |
|---|---|---|
| GET | `/api/meta` | Mois utilisés, compagnies, aéroports, résultats |
| GET | `/api/flights?date=2026-09-15&origin=ORD&dest=LGA` | Vols réels du mois de test (filtres : compagnie, numéro, départ, arrivée) |
| GET | `/api/flights/{id}` | Risque, facteurs et ce qui s'est passé pour un vol réel |
| GET | `/api/flights/random?late=true` | Un vol réel au hasard |
| POST | `/api/predict` | Vol imaginé : `{"carrier":"UA","origin":"ORD","dest":"LGA","date":"2027-01-02","dep_time":"18:30"}` |
| GET | `/api/stats` | Statistiques du mois de test et métriques détaillées |

Documentation interactive : `/api/docs`.

## Lancer en local

```bash
pip install -e ".[api,pipeline,dev]"
python -m flightdelay.download --months 25 --out data/clean   # 14 M de vols, environ 4 min sur GitHub Actions
python -m flightdelay.train --data data/clean --out artifacts   # environ 2 min sur GitHub Actions (16 Go de RAM)
ARTIFACTS_DIR=artifacts uvicorn api.main:app --reload            # http://localhost:8000
pytest -q
```

## Structure

```
flightdelay/
├── data.py        lecture des fichiers BTS, nettoyage, cible
├── download.py    téléchargement des derniers mois publiés
├── features.py    variables : heure, trafic prévu, journée de l'avion, jours fériés
├── train.py       entraînement, calibration, évaluation, artefacts
├── model.py       prédiction et explication (utilisé par l'API)
└── synthetic.py   données factices au format BTS pour les tests
api/main.py        API FastAPI
web/               page de démo (HTML, CSS, JavaScript sans framework, polices auto-hébergées)
tests/             pytest
```

## Limites

- Vols intérieurs américains uniquement : c'est la seule base publique qui donne l'heure réelle de chaque vol. En Europe ou
  en Turquie, seules des moyennes sont publiées.
- Le mode « Imaginer un vol » remplace le trafic et la journée de l'avion par leurs valeurs habituelles pour cette route,
  ce jour de la semaine et cette heure.
- Les causes affichées sont celles déclarées par les compagnies à BTS.
