# Ponctuel: will this flight be late?

[Français](README.md) | **English**

**A machine learning model estimates the risk that a flight arrives 15 minutes late or more, and explains why.**
Two countries, one model each: the **United States** (U.S. Department of Transportation data) and **Brazil** (data from ANAC,
the Brazilian civil aviation agency). Updated every month by an automated pipeline on GitHub Actions.

**Live, in English and French: https://flight-delay-lv0s.onrender.com/?lang=en** (free instance: the first load can take a
minute if it was asleep). API documentation: https://flight-delay-lv0s.onrender.com/api/docs

The screenshots below show the French version of the site.

![The map: airports colored by share of late flights, busiest routes, flight search](docs/carte.png)

## What the site does

| Screen | Purpose |
|---|---|
| **Map** | Pick a country, United States or Brazil. Airports colored by their share of late flights (size: number of flights), the busiest routes, and a flight search: origin, destination, date, time, airline. |
| **Airport** | Click an airport: its share of late flights, its delays by departure hour, and its most frequent destinations, drawn on the map. |
| **Prediction** | The risk that a flight arrives 15 minutes late or more, the reasons that push it up or down, and the risk at each hour of the day on the same route: a click on the curve recomputes it. |
| **The model** | Results on the test month, accuracy of the probabilities, most useful features, causes of delays, limits. |

![Prediction for a flight, on desktop and phone](docs/prediction.png)

## Results

Tested on **September 2026** (563,591 flights never seen before), trained on September 2024 to July 2026, tuned on August 2026.

| | AUC | PR-AUC | Brier |
|---|---|---|---|
| **LightGBM model** | **0.709** | **0.403** | **0.161** |
| Simple rule: the airline's share of late flights at that hour | 0.650 | 0.327 | 0.168 |
| Chance | 0.500 | 0.229 | |

- 22.9% of the flights in the test month arrived late. Among the **10% of flights rated riskiest, 49.8%** did, more than
  twice as many.
- Flights are well ranked: from the 10% rated safest to the 10% rated riskiest, the actual share of late flights climbs from
  6% to 50%. On this test month the probabilities are slightly too low, by 1 to 6 points depending on the group: calibration
  is set on the previous month, and the overall level of delays changes from one month to the next (chart in the "The model"
  tab).
- An AUC around 0.71 is expected for this problem: most delays come from weather and same-day incidents, which nothing known
  in advance can predict. The model ranks flights by risk; it does not say which one will be late.

!["The model" page: results, accuracy of the probabilities, features, causes of delays](docs/modele.png)

These are the results of the first release. Up-to-date figures are in the "The model" tab of the site; they are recomputed at
each training run (`metrics.json` in the
[`model-latest`](https://github.com/Khadimrass/flight-delay/releases/tag/model-latest) release).

### Brazil

Same method, on ANAC data. Tested on **October 2026** (66,771 flights never seen before), with 25 months of data:

| | AUC | PR-AUC | Brier |
|---|---|---|---|
| **LightGBM model** | **0.681** | **0.335** | **0.143** |
| Simple rule: the airline's share of late flights at that hour | 0.604 | 0.255 | 0.148 |

- 18.6% of flights arrived late; among the 10% rated riskiest, 42.2%.
- The level of delays changes a lot from month to month in Brazil. Probabilities are therefore calibrated on the last **six**
  months, and the model is then retrained with those months. Over six test months (May to October 2026), the average gap
  between announced risk and actual delays drops from 3.2 to 2.1 points. It stays larger in some months: 5.9 points in
  October 2026.

![The map of Brazil](docs/bresil.png)

## The data

**Bureau of Transportation Statistics, Reporting Carrier On-Time Performance**: one row per domestic flight of the U.S.
airlines that report their data (about 600,000 flights a month), with the scheduled time, the actual time, the delay, the
cancellation and the cause of the delay. Public data, released about a month and a half later (between the 15th and the 20th).

- **Target**: arrival delay of 15 minutes or more, the official definition of a late flight in the United States.
- **Diverted** flights are removed (no comparable arrival time). **Cancelled** flights are kept for the statistics but left out
  of the target: predicting a cancellation is a different problem.
- 25 months: the test month has already been seen a year earlier, so the model can learn seasonality.

**ANAC, Voo Regular Ativo (VRA)** for Brazil: one row per flight, released about four weeks after the end of the month. Only
regular domestic passenger flights are kept. Differences from the United States (`flightdelay/bresil.py`):

- No tail number and no cause of delay: the "aircraft's day" feature does not exist in this model.
- All times are in Brasília time: they are converted to the local time of each airport.
- Airports use ICAO codes (SBGR): they are converted to IATA codes (GRU). A speed check spots those whose code has been
  reassigned, which would be misplaced on the map.

## The method

**Only information known in advance.** Every feature is computed from the flight schedule, published weeks before departure:
airline, airports, departure and arrival times, day, month, distance, scheduled duration, **scheduled traffic** at the airport
in that hour and that day, **position of the flight in the aircraft's day** (a delay spreads from one flight to the next: an
aircraft's 5th flight of the day is far more exposed than its first), and proximity of a public holiday. Neither the day's
weather nor the previous flight's delay is used: they improve the score but are only known at the last minute.

**Split by time, never at random.** The last month is the test set, the one before it the validation set, the rest is for
training (6 million flights sampled from 13.5 million). A random split would mix flights from the same day in training and
test, and inflate the results.

**LightGBM** with airlines and airports as native categorical features (more than 360 airports), early stopping on the
validation set, then **isotonic calibration** on that same month so that "30%" means 30%.

**An explanation for each prediction**, from the SHAP contributions of the trees (`pred_contrib` in LightGBM), grouped into
readable factors ("Departure time", "Aircraft's day", "Departure traffic"…).

**Baseline.** The model is compared with a simple rule: the airline's historical share of late flights at the departure hour.

## The website

React 19 and TypeScript, built with Vite, served by the FastAPI API (a single Docker image).

- **Tailwind CSS 4** with colors as CSS variables: light and **dark mode**, choice kept in the browser.
- **React Router** (one shareable address per screen: `/aeroport/ORD`, `/prediction?from=ORD&to=LGA&…`) and **TanStack Query**
  for API calls (cache, loading, errors, previous value kept while recomputing).
- **SVG map** with d3-geo (Albers USA projection) and the us-atlas borders, simplified to 27 KB. The map stays in place when
  the screen changes; each screen chooses what it shows. Routes animated with **Motion**, and a plane that flies along the
  predicted route.
- **English and French**: the site's text, the explanations and the errors returned by the API. The language follows the
  browser, the choice is kept, and `?lang=en` opens the site in English.
- **Accessibility**: airport field as a combobox (arrows, Enter, Escape), targets of at least 44 px, main airports reachable
  with the keyboard, animations turned off when the system asks for it.
- **Tests**: Vitest and Testing Library (risk scale, airport search, formats, languages, keyboard input, prediction page with
  a simulated API). Linted with oxlint.

![Dark mode](docs/sombre.png)

## The automated pipeline

```
GitHub Actions, on the 17th, 21st, 25th and 28th of the month (pipeline.yml)
  stops right away if the published model already includes the latest BTS month, otherwise:
  1. downloads the last 25 months published by BTS
  2. cleans them (Parquet)
  3. trains and evaluates
  4. publishes model.txt, calibration, statistics and the demo month in the "model-latest" release

Render (multi-stage Dockerfile)
  1. builds the React site (Node)
  2. installs the Python API
  3. copies a fallback model
  on startup (so at each wake-up): takes the model from the release if it is more recent
```

CI (`ci.yml`) checks the API (ruff, pytest) and the site (oxlint, TypeScript, Vitest, build) on every push. The API tests run
on **synthetic data in the BTS format** (`flightdelay/synthetic.py`), where delays follow known rules that the model has to
find.

## API

| Method | Route | Purpose |
|---|---|---|
| GET | `/api/meta` | Months used, airlines, airports, results |
| GET | `/api/map` | Airports (coordinates, flights, share of late flights) and busiest routes of the test month |
| GET | `/api/airports/ORD` | One airport: delays by hour, most frequent destinations |
| GET | `/api/flights?date=2026-09-15&origin=ORD&dest=LGA` | Actual flights of the test month (filters: airline, number, origin, destination) |
| GET | `/api/flights/{id}` | Risk, factors and what happened, for an actual flight |
| GET | `/api/flights/random?late=true` | A random actual flight |
| POST | `/api/predict` | Future flight: `{"carrier":"UA","origin":"ORD","dest":"LGA","date":"2027-01-02","dep_time":"18:30","lang":"en"}`. Also returns the risk at each hour of the day on the route. |
| GET | `/api/stats` | Statistics of the test month and detailed metrics |

Interactive documentation: `/api/docs`.

## Run it locally

```bash
pip install -e ".[api,pipeline,dev]"
python -m flightdelay.download --months 25 --out data/clean   # 14 M flights, about 4 min on GitHub Actions
python -m flightdelay.train --data data/clean --out artifacts   # about 2 min on GitHub Actions (16 GB of RAM)
ARTIFACTS_DIR=artifacts uvicorn api.main:app --reload            # API on http://localhost:8000
pytest -q

cd frontend
npm install
npm run dev     # site on http://localhost:5173, /api calls go to the API above
npm test
```

## Structure

The code and its comments are in French.

```
flightdelay/
├── data.py         reads the BTS files, cleaning, target
├── bresil.py       same work for the ANAC files (Brazil)
├── download.py     downloads the latest published months
├── features.py     features: time, scheduled traffic, aircraft's day, public holidays
├── train.py        training, calibration, evaluation, artifacts
├── model.py        prediction, explanation, map and airport data (used by the API)
├── airports.csv    airport coordinates (OpenFlights)
└── synthetic.py    synthetic data in the BTS format for the tests
api/main.py         FastAPI API, which also serves the built site
frontend/src/
├── pages/          Map, Airport, Prediction, The model
├── components/     SVG map, search, charts, header
└── lib/            API calls, translations, risk scale, formats
tests/              pytest
```

## Limits

- Domestic flights in the United States and Brazil only: their public data give the actual time of each flight. In Europe or
  Turkey, only averages are published.
- The prediction for a future flight replaces traffic and the aircraft's day with their usual values for that route, day of
  the week and hour.
- The causes shown are those reported by the airlines to BTS.

Airport coordinates: [OpenFlights](https://openflights.org/data.html) (ODbL license). Borders: us-atlas (U.S. Census Bureau).
