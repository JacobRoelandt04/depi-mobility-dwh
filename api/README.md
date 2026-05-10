# DEPI Web API

REST API voor het Data Engineering Project I (2025-2026). Ontsluit het MS SQL
DWH (`fietstellingen`, `weer`, `Blue Bike`, `NMBS`) via stored procedures, met
input validatie, gestructureerde foutrespons, file-based logging + functionele
metrics, en automatische OpenAPI documentatie.

> **Stack:** FastAPI · Pydantic v2 · SQLAlchemy 2 · pyodbc · uvicorn · Docker

---

## Inhoud

* [Snelstart](#snelstart)
* [Configuratie](#configuratie)
* [Endpoints](#endpoints)
* [Stored procedures](#stored-procedures)
* [Logging & metrics](#logging--metrics)
* [Authenticatie](#authenticatie)
* [Tests](#tests)
* [OpenAPI / Swagger](#openapi--swagger)
* [Projectstructuur](#projectstructuur)
* [Deployment op de VM](#deployment-op-de-vm)
* [Voorbeelden (curl)](#voorbeelden-curl)

---

## Snelstart

### Lokaal (zonder Docker)

```bash
# vanuit project root
cd api
cp .env.example .env             # vul DB_PASS en API_KEY aan
pip install -r requirements.txt
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Surf naar [http://localhost:8000/docs](http://localhost:8000/docs) voor de
interactieve Swagger UI of [http://localhost:8000/redoc](http://localhost:8000/redoc)
voor ReDoc.

### Met Docker Compose (aangeraden)

Vanuit de `api/` map:

```bash
cp .env.example .env             # vul DB_PASS en API_KEY aan
docker compose up -d --build     # bouwen + starten in achtergrond
docker compose logs -f api       # live logs
docker compose ps                # status
docker compose down              # stoppen + verwijderen
```

Of vanuit de project root:

```bash
docker compose -f api/docker-compose.yml up -d --build
```

> De ODBC driver (`msodbcsql18`) wordt in de image geïnstalleerd; je hoeft
> dus niets op de host te installeren.

### Met losse `docker run`

Als je geen Compose hebt, vanuit de **project root**:

```bash
docker build -t depi-api -f api/Dockerfile .
docker run -d --name depi-api --restart unless-stopped --network host \
    --env-file api/.env \
    -v "$(pwd)/logs:/srv/logs" \
    -v "$(pwd)/data:/srv/data" \
    depi-api
```

---

## Configuratie

Alle waarden worden uit environment variables geladen (en optioneel uit een
`.env`-bestand naast `api/`). Zie [`.env.example`](.env.example).

| Variabele                    | Default                          | Toelichting                                              |
| ---------------------------- | -------------------------------- | -------------------------------------------------------- |
| `API_KEY`                    | `change-me`                      | Sleutel voor `POST /dwh/refresh`.                        |
| `DB_USER` / `DB_PASS`        | `sa` / —                         | SQL Server credentials.                                   |
| `DB_HOST` / `DB_PORT`        | `localhost` / `1433`             | Network adres.                                           |
| `DB_NAME`                    | `DWH`                            | Databank.                                                 |
| `ODBC_DRIVER`                | `ODBC Driver 18 for SQL Server`  | Match met `odbcinst -q -d`.                              |
| `LOG_DIR`                    | `logs/api`                       | Pad naar log files.                                      |
| `LOG_KEEP_LATEST`            | `10`                             | Aantal te bewaren bestanden per categorie.               |
| `LOG_METRICS_FLUSH_SECONDS`  | `60`                             | Hoe vaak metrics naar disk geflushed worden.             |
| `ENVIRONMENT`                | `dev`                            | Vrij label voor health-check.                            |

---

## Endpoints

| Methode | Pad                                                  | Beschrijving                                                                                                     |
| :-----: | ---------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------- |
| `GET`   | `/health`                                            | Liveness + DB-ping.                                                                                              |
| `GET`   | `/metrics`                                           | Functionele metrics (count + avg/max ms per operatie).                                                           |
| `GET`   | `/counting-points`                                   | Alle telpalen.                                                                                                   |
| `GET`   | `/counting-points/{id}/counts?period=…`              | Totaal aantal fietsers sinds begin van **dag · week · maand · jaar**.                                            |
| `GET`   | `/counting-points/{id}/counts?date=YYYY-MM-DD`       | Totaal aantal fietsers op een specifieke dag in het verleden.                                                    |
| `GET`   | `/counting-points/{id}/counts/range?from_date=…&to_date=…` | (bonus) Tellingen voor een datumrange.                                                                       |
| `GET`   | `/weather-stations`                                  | Alle weerstations.                                                                                               |
| `GET`   | `/weather-stations/{id}/measurements?date=…`         | Avg windsnelheid (10m) + max windvlaag op die dag.                                                               |
| `GET`   | `/weather-stations/{id}/measurements/range?…`        | (bonus) Volledige meteo voor een range.                                                                          |
| `GET`   | `/bluebike-stations`                                 | Alle Blue Bike-locaties.                                                                                         |
| `GET`   | `/bluebike-stations/availability/extremes`           | Min en max aantal beschikbare fietsen per locatie tijdens de **afgelopen 7 dagen**.                              |
| `GET`   | `/nmbs-stations`                                     | (bonus) Alle NMBS-stations.                                                                                      |
| `GET`   | `/nmbs-stations/{key}/arrivals?date=…`               | (bonus) Aantal aankomsten op een dag.                                                                            |
| `GET`   | `/co2-stations`                                      | Alle luchtkwaliteit / CO2 meetstations.                                                                          |
| `GET`   | `/co2-stations/{station_id}`                         | Details van één station incl. sensoren (parameters die het meet).                                                |
| `GET`   | `/co2-stations/{station_id}/measurements?date=…`     | Aggregaten per sensor (avg/min/max + observations) voor een dag.                                                 |
| `GET`   | `/dwh/stats`                                         | (bonus) Aantal rijen per dim/fact tabel.                                                                         |
| `POST`  | `/dwh/refresh`                                       | **🔒 vereist `X-API-Key`** — forceert een volledige DWH-update via de bestaande ETL.                              |
| `GET`   | `/docs`, `/redoc`, `/openapi.json`                   | Auto-gegenereerde documentatie.                                                                                  |

### Foutrespons-formaat

Alle fouten gebruiken dezelfde JSON envelope:

```json
{
  "error": "counting_point_not_found",
  "message": "Telpaal '999' bestaat niet.",
  "details": { "counting_point_id": "999" }
}
```

| HTTP | Wanneer                                                                                                |
| ---- | ------------------------------------------------------------------------------------------------------ |
| 400  | Ontbrekende of conflicterende parameters.                                                              |
| 401  | API key ontbreekt of is ongeldig (alleen op beschermde endpoints).                                     |
| 404  | Resource niet gevonden (telpaal, weerstation, …).                                                      |
| 409  | Refresh loopt reeds (lock-file aanwezig).                                                              |
| 422  | Pydantic-validatie of business-rule (bv. datum in toekomst, omgekeerde range).                         |
| 503  | Databank niet bereikbaar.                                                                              |
| 500  | Onverwachte serverfout.                                                                                |

---

## Stored procedures

De backend roept stored procedures aan in MS SQL Server in plaats van inline
SQL. Het volledige script staat in
[`../dwh/stored_procedures.sql`](../dwh/stored_procedures.sql).

| SP                              | Endpoint                                          |
| ------------------------------- | ------------------------------------------------- |
| `usp_GetCountsByPeriod`         | `GET /counting-points/{id}/counts?period=…`       |
| `usp_GetCountsByDate`           | `GET /counting-points/{id}/counts?date=…`         |
| `usp_GetCountsRange`            | `GET /counting-points/{id}/counts/range`          |
| `usp_GetWeatherByDay`           | `GET /weather-stations/{id}/measurements`         |
| `usp_GetWeatherRange`           | `GET /weather-stations/{id}/measurements/range`   |
| `usp_GetBlueBikeExtremes7Days`  | `GET /bluebike-stations/availability/extremes`    |
| `usp_GetNMBSArrivalsByDay`      | `GET /nmbs-stations/{key}/arrivals`               |
| `usp_GetCo2MeasurementsByDay`   | `GET /co2-stations/{id}/measurements`             |
| `usp_GetCo2StationDetail`       | `GET /co2-stations/{id}`                          |
| `usp_GetDwhStats`               | `GET /dwh/stats`                                  |
| `usp_ListCountingPoints`        | `GET /counting-points`                            |
| `usp_ListWeatherStations`       | `GET /weather-stations`                           |
| `usp_ListBlueBikeStations`      | `GET /bluebike-stations`                          |
| `usp_ListNMBSStations`          | `GET /nmbs-stations`                              |
| `usp_ListCo2Stations`           | `GET /co2-stations`                               |

**Deploy**:

```bash
sqlcmd -S localhost -U sa -P "$DB_PASS" -d DWH -i dwh/stored_procedures.sql
```

Het script is idempotent (`DROP PROCEDURE IF EXISTS` aan de top).

---

## Logging & metrics

### File-based logs

Onder `logs/api/` worden drie categorieën gelogd, met een nieuw bestand per
applicatiestart. Bij elke start prunen we automatisch zodat slechts
`LOG_KEEP_LATEST` (default 10) bestanden per categorie blijven.

| Bestand                  | Inhoud                                                                                                          |
| ------------------------ | --------------------------------------------------------------------------------------------------------------- |
| `access_<ts>.log`        | Eén regel per request: timestamp, client IP, method, route-template, query, status, duur in ms.                 |
| `error_<ts>.log`         | Warnings + uitzonderingen (5xx pad, DB fouten, …).                                                              |
| `metrics_<ts>.log`       | Periodieke snapshot (`LOG_METRICS_FLUSH_SECONDS`) van de in-memory metrics-tabel.                               |

### Functionele metrics

`GET /metrics` levert het live in-memory dict:

```json
{
  "uptime_seconds": 1832.4,
  "operation_count": 6,
  "operations": [
    {
      "operation": "GET /counting-points/{counting_point_id}/counts",
      "method": "GET",
      "route":  "/counting-points/{counting_point_id}/counts",
      "count":  41,
      "avg_ms": 14.6,
      "max_ms": 53.2,
      "errors": 0,
      "last_status": 200
    }
  ]
}
```

Deze data wordt automatisch geüpdatet door de `MetricsMiddleware` op elke
request en aggregeert per **route-template** (dus `/counting-points/{id}/counts`
ipv `/counting-points/GTL2/counts`).

---

## Authenticatie

Alleen `POST /dwh/refresh` is beschermd. Stuur een API key via header:

```
X-API-Key: <api_key>
```

```bash
curl -X POST -H "X-API-Key: $API_KEY" http://localhost:8000/dwh/refresh
```

Concurrent refreshes worden geblokkeerd via een lock-bestand
(`logs/api/dwh_refresh.lock`). Bij een tweede request volgt **HTTP 409**.

---

## Tests

```bash
cd api
pytest -v
```

De tests draaien hermetisch: er is **geen** SQL Server nodig. Via
`tests/conftest.py` worden:

* `app.core.db.get_engine` en `get_connection` gemockt
* `call_sp` / `fetch_one` per router-module vervangen door fakes met
  instelbare resultaten

Coverage:

* lijsten (200)
* `period` modus + `date` modus + `range` modus
* 404 (onbekende resource)
* 422 (datum in toekomst, omgekeerde range, ontbrekende/conflicterende query
  parameters, ongeldige enum)
* 401 (API key ontbreekt / fout)
* 409 (refresh-lock aanwezig)
* `/metrics` registreert middleware-getelde requests

---

## OpenAPI / Swagger

* `GET /openapi.json` — live spec uit de app.
* `GET /docs` — Swagger UI (interactief, met "Try it out"-knoppen).
* `GET /redoc` — ReDoc.
* `openapi.json` (committed) — stilstaande snapshot:

```bash
cd api
python scripts/dump_openapi.py
```

---

## Projectstructuur

```
api/
├── app/
│   ├── main.py                  # FastAPI app factory
│   ├── core/
│   │   ├── config.py            # Settings via pydantic-settings
│   │   ├── db.py                # Engine, get_db, call_sp helper
│   │   ├── auth.py              # X-API-Key dependency
│   │   ├── errors.py            # Centrale fout-envelopen
│   │   ├── logging.py           # File-based log setup (3 categorieën, rotatie)
│   │   └── metrics.py           # Middleware + in-memory metrics + flush
│   ├── routers/
│   │   ├── counting_points.py
│   │   ├── weather.py
│   │   ├── bluebike.py
│   │   ├── nmbs.py              # bonus
│   │   ├── dwh.py               # /dwh/refresh + /dwh/stats
│   │   └── meta.py              # /health + /metrics
│   └── schemas/                 # Pydantic response models
├── tests/                       # pytest, hermetisch
├── postman/
│   └── DEPI_API.postman_collection.json
├── scripts/
│   └── dump_openapi.py
├── docker-compose.yml           # Compose service definitie
├── Dockerfile
├── .dockerignore
├── .env.example
├── requirements.txt
├── openapi.json                 # gegenereerde snapshot
└── README.md
```

---

## Deployment op de VM

1. SSH naar de Ubuntu VM en zorg dat MS SQL Server bereikbaar is.
2. `git pull` op de repository.
3. Vul `api/.env` in met productie-credentials (`cp api/.env.example api/.env`).
4. Pas de stored procedures eerst toe (zelf-signed cert → `-C`):

   ```bash
   sqlcmd -S localhost -U sa -P "$DB_PASS" -d DWH -C -i dwh/stored_procedures.sql
   ```
5. Bouw + start de container via Compose:

   ```bash
   cd api
   docker compose up -d --build
   ```
6. Open zo nodig poort 8000 in `ufw` / firewall (vaak niet vereist als
   upstream firewall dit afhandelt).
7. Verifieer: `curl http://localhost:8000/health` (op de VM zelf) of
   via een SSH-tunnel vanuit je laptop:

   ```bash
   ssh -L 8000:localhost:8000 -p <poort> <user>@<gateway>
   # daarna in een tweede laptop-terminal:
   curl http://localhost:8000/health
   ```

---

## Voorbeelden (curl)

```bash
# Lijsten
curl http://localhost:8000/counting-points
curl http://localhost:8000/weather-stations
curl http://localhost:8000/bluebike-stations

# Aantal fietsers vandaag voor telpaal GTL2
curl "http://localhost:8000/counting-points/GTL2/counts?period=day"

# Aantal fietsers op 15 april 2026 voor telpaal GTL2
curl "http://localhost:8000/counting-points/GTL2/counts?date=2026-04-15"

# Wind op 15 april 2026 voor weerstation GENT
curl "http://localhost:8000/weather-stations/GENT/measurements?date=2026-04-15"

# Min/max beschikbaarheid van Blue Bike fietsen — laatste 7 dagen
curl http://localhost:8000/bluebike-stations/availability/extremes

# Forceer DWH refresh (vereist API key)
curl -X POST -H "X-API-Key: $API_KEY" http://localhost:8000/dwh/refresh

# Metrics
curl http://localhost:8000/metrics | jq
```
