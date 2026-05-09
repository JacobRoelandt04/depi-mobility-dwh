# DEPI 2025-2026 — Projectdocumentatie

Volledige technische documentatie voor het DEPI-project van groep G07. Bevat alles wat nodig is om het project op een lege VM uit te rollen, te onderhouden en te debuggen.

---

## Inhoud

1. [Overzicht](#1-overzicht)
2. [Architectuur](#2-architectuur)
3. [Repository-structuur](#3-repository-structuur)
4. [Vereisten](#4-vereisten)
5. [Deployment vanaf nul](#5-deployment-vanaf-nul)
   - 5.1 [Repo clonen](#51-repo-clonen)
   - 5.2 [Environment files](#52-environment-files)
   - 5.3 [SQL Server starten](#53-sql-server-starten)
   - 5.4 [DDL toepassen](#54-ddl-toepassen)
   - 5.5 [Stored procedures](#55-stored-procedures)
   - 5.6 [Migraties](#56-migraties)
   - 5.7 [Initiële data](#57-initiële-data)
   - 5.8 [ETL eerste keer](#58-etl-eerste-keer)
   - 5.9 [API container](#59-api-container)
   - 5.10 [Discord bot](#510-discord-bot)
   - 5.11 [Scrapers / cron](#511-scrapers--cron)
6. [Operationeel](#6-operationeel)
   - 6.1 [DWH refresh](#61-dwh-refresh)
   - 6.2 [Backups](#62-backups)
   - 6.3 [Logs](#63-logs)
   - 6.4 [Tests](#64-tests)
7. [Componenten](#7-componenten)
   - 7.1 [DWH (sterschema, SCD)](#71-dwh)
   - 7.2 [ETL pipeline](#72-etl-pipeline)
   - 7.3 [REST API](#73-rest-api)
   - 7.4 [Scrapers](#74-scrapers)
   - 7.5 [Discord bot](#75-discord-bot)
   - 7.6 [Machine learning / pandas / PowerBI](#76-deliverables-ml--pandas--powerbi)
8. [Configuratie-referentie](#8-configuratie-referentie)
9. [Onderhoud & migraties](#9-onderhoud--migraties)
10. [Troubleshooting](#10-troubleshooting)
11. [VM-toegang](#11-vm-toegang)

---

## 1. Overzicht

DEPI = Data Engineering Project I (HoGent, academiejaar 2025-2026). Dit project bouwt een data warehouse rond mobiliteit in en rond Gent (fietstellingen, weer, Blue Bike, NMBS) en personeels-/student-mobiliteit van HoGent. Bovenop het DWH draaien:

- **REST API** (FastAPI) voor publieke read-endpoints en een beveiligde refresh-trigger.
- **ETL pipeline** (Python + pandas + SQLAlchemy) die scraped CSV's normaliseert naar dim/fact-tabellen.
- **Scrapers** (Python + bash) voor externe bronnen (meteo.be, NMBS API, Blue Bike, Gmail).
- **Discord bot** voor Scraping status TODO.
- **ML- / pandas- / PowerBI-deliverables** per groepslid.

Groepsleden: Jacob Roelandt, lid1, lid2.

---

## 2. Architectuur

```
┌──────────────┐    cron     ┌──────────────┐
│  Externe API │◀────────────│   Scrapers   │  (Python / bash)
│ (meteo, NMBS,│             │  scrape/     │
│  BlueBike)   │             └──────┬───────┘
└──────────────┘                    │ CSV
                                    ▼
                              ┌──────────────┐
                              │  data/       │  (volume gemount in container)
                              └──────┬───────┘
                                     │
                              ┌──────▼───────┐  pandas        ┌────────────────┐
                              │  ETL         │───────────────▶│  MS SQL Server │
                              │  dwh/etl/    │  pyodbc        │  DWH (Docker)  │
                              └──────┬───────┘                └────────┬───────┘
                                     │ trigger                         │
                              ┌──────▼───────┐  pyodbc                 │
                              │  REST API    │◀───────────────────────┘
                              │  api/        |  (Docker, host network)
                              └──────────────┘
                                     ▲
                                     │ HTTP
                              ┌──────┴───────┐
                              │  Consumers   │  (PowerBI, Streamlit, curl)
                              └──────────────┘
```

Sterschema in [`sterschema/`](./sterschema/).

---

## 3. Repository-structuur

```
.
├── api/                       FastAPI service (zie api/README.md)
│   ├── app/                     core, routers, schemas
│   ├── tests/                   hermetische pytest (mocks DB)
│   ├── scripts/dump_openapi.py
│   ├── postman/                 Postman-collectie
│   ├── Dockerfile + docker-compose.yml
│   └── .env.example
├── dwh/
│   ├── DDL.sql                  schema (idempotent, drops + creates)
│   ├── stored_procedures.sql    usp_* gebruikt door API
│   ├── migrations/              datum-geprefixte ALTER-scripts
│   ├── etl/                     ETL pipeline (main.py + per-bron etl_*.py)
│   ├── docker-compose.yml       SQL Server 2025 container
│   ├── backupDWH.sh             full/diff backup helper
│   ├── unitTest.py
│   └── weerdata/                losse weerscript
├── scrape/                    bronnen-scrapers (cron-driven)
├── discord-bot/               todo-tracker bot (Docker)
├── machine-learning/          notebooks per lid + Streamlit-app (deel2/)
├── pandas/                    individuele pandas-analyses
├── powerbi/                   PowerBI-bestanden per lid
├── sterschema/                drawio + PNG van het sterschema
├── data/                      bron- + gestaagde CSV's (volume-mount)
├── tests/
│   ├── databaseTesten/         live-DB integratietests (pytest)
│   └── utils/                  SanityCheck.sql, StorageCheck.sql
├── requirements.txt           overkoepelend (alle componenten)
├── README.md                  korte intro
└── doc.md                     dit document
```

---

## 4. Vereisten

Op een verse VM (Ubuntu/Debian aanbevolen):

| Software | Versie | Doel |
| --- | --- | --- |
| Linux | recente kernel | host |
| Docker Engine + compose v2 | 24+ | SQL Server, API, bot |
| git | 2.30+ | repo clonen |
| Python | 3.11+ | ETL, scrapers (host-side) |
| sqlcmd (mssql-tools18) | 18+ | DDL/migraties toepassen vanaf host |
| ODBC Driver 18 for SQL Server | 18+ | host-side ETL via pyodbc |
| cron (of systemd timer) | — | periodieke scrapers |
| Open uitgaand internet | — | externe API's |
| Open inkomend TCP 8000 | — | API-toegang (afgeschermd door firewall of SSH-tunnel) |

Niet nodig op de VM: PowerBI, JupyterLab, Streamlit (lokaal werk).

---

## 5. Deployment vanaf nul

Onderstaande stappen geven een werkend DWH + API + bot op een lege VM. Ze gaan ervan uit dat je als gewone gebruiker werkt met sudo voor systeeminstallaties.

### 5.1 Repo clonen

```bash
git clone git@github.com:HoGentTIN/data-engineering-project-i-2025-2026-dep-g07.git ~/repository
cd ~/repository
```

### 5.2 Environment files

Drie afzonderlijke `.env`-bestanden zijn nodig. Geen ervan zit in git.

```bash
# Project-root: gebruikt door ETL en scrapers
cat > .env <<'EOF'
DB_USER=sa
DB_PASS=<sterk-wachtwoord>
DB_HOST=localhost
DB_NAME=DWH
EOF

# API
cp api/.env.example api/.env
# vul DB_PASS aan (zelfde als boven) + genereer API_KEY:
python3 -c "import secrets; print(secrets.token_urlsafe(32))"
# plak resultaat als API_KEY=… in api/.env

# Discord bot
cp discord-bot/.env.example discord-bot/.env
# vul DISCORD_TOKEN + CHANNEL_ID
```

> SA-wachtwoord moet voldoen aan SQL-Server complexity (≥ 8 tekens, mix hoofd/klein/cijfer/symbool).

### 5.3 SQL Server starten

```bash
cd ~/repository/dwh
docker compose up -d
docker compose logs -f sqlserver | head -20   # verifieer "SQL Server is now ready"
```

`dwh/docker-compose.yml` start `mcr.microsoft.com/mssql/server:2025-latest` op poort 1433 met een persistent volume `sqlserver_data` en een bind-mount op `./backups` voor `.bak`-bestanden.

> Pas SA-wachtwoord aan in `dwh/docker-compose.yml` vóór de eerste start. Default in repo is een placeholder.

### 5.4 DDL toepassen

Maakt de database `DWH` + alle dim/fact-tabellen.

```bash
cd ~/repository
sqlcmd -S localhost -U sa -P "$DB_PASS" -C -i dwh/DDL.sql
```

Het script is **destructief idempotent**: bovenaan staan `DROP TABLE IF EXISTS` voor alle tabellen. Voer het dus enkel uit op een nieuwe DWH of na een bewuste reset.

### 5.5 Stored procedures

```bash
sqlcmd -S localhost -U sa -P "$DB_PASS" -d DWH -C -i dwh/stored_procedures.sql
```

Dit script is wél veilig idempotent (drop + create per `usp_*`). Het gebruikt de stored procs in [§ 7.3](#73-rest-api).

### 5.6 Migraties

In `dwh/migrations/` staan datum-geprefixte ALTER-scripts. Ze zijn idempotent en kunnen ook op een verse DB lopen — DDL.sql bevat al het eindstadium-schema, dus migraties zijn er primair voor reeds gevulde DB's.

```bash
ls dwh/migrations/
# Voer ze in volgorde uit (alfabetisch sorteren op datum-prefix):
for f in dwh/migrations/*.sql; do
    echo "==> $f"
    sqlcmd -S localhost -U sa -P "$DB_PASS" -d DWH -C -b -i "$f" || break
done
```

Op een verse VM zijn de migraties inhoudelijk `no-op` — `IF COL_LENGTH(...) IS NULL`-checks zorgen dat ze niet dubbel uitvoeren.

### 5.7 Initiële data

`data/` bevat zowel **statische bron-CSV's** (mee-gecommit) als runtime-scraper-output (gitignored). Statische bestanden — o.a. `Aantallen_per_Entiteit.csv`, `DimLocation.csv`, `zipcodes_num_nl_2025.xls`, `fietsvergoedingen_personeel_HOGENT_2024_2025.csv` — zijn nodig voor de ETL.

Eenmalig de scrapers laten draaien om de runtime-CSV's op te bouwen voordat de eerste ETL gebeurt:

```bash
cd ~/repository/scrape
# Activeer venv met requirements.txt uit project-root
python3 -m venv ../.venv && source ../.venv/bin/activate
pip install -r ../requirements.txt

python bluebike.py        # data/bluebike/*.csv
python nmbs.py            # data/nmbs/*.csv
bash weerdataScript.sh    # data/weerdata/wekelijkseWeerdata.csv
python co2Script.py
python meteo.py
# Locatie_telpalen.ipynb en gmail-fietsvergoedingen-scrape.ipynb manueel uitvoeren
```

> Gmail-scraper vereist een geldig OAuth-token (`scrape/gmail_token.json`) na manuele OAuth-flow. Niet committen.

### 5.8 ETL eerste keer

```bash
cd ~/repository
source .venv/bin/activate
python dwh/etl/main.py
# Of stil: python dwh/etl/main.py -q
```

Logs in `logs/etl/main_<timestamp>.log`. ETL behandelt dim's vóór facts, stage't grote CSV's (`.processing` rename) om race-conditions met scrapers te vermijden en ruimt op na succes.

### 5.9 API container

```bash
cd ~/repository/api
docker compose up -d --build
docker compose logs -f api
curl http://localhost:8000/health
```

Container draait met `network_mode: host` zodat `DB_HOST=localhost` direct de SQL-server bereikt. Logs en data worden via bind-mounts gedeeld met de host (`../logs`, `../data`).

Swagger UI: http://localhost:8000/docs (lokaal) of via SSH-tunnel — zie [§ 11](#11-vm-toegang).

### 5.10 Discord bot

```bash
cd ~/repository/discord-bot
docker build -t depi-bot .
docker run -d --name depi-bot --restart unless-stopped \
    --env-file .env \
    -v "$(pwd)/data:/data" \
    depi-bot
docker logs -f depi-bot
```

Bot heeft message-content + reaction intents nodig (in Discord developer portal aanzetten).

### 5.11 Scrapers / cron

Scrapers schrijven naar `data/`. Voorbeeldcron (gebruikersniveau, niet root):

```cron
# m h dom mon dow  command
*/15 * * * *  cd ~/repository && .venv/bin/python scrape/bluebike.py >> logs/scrape/bluebike.log 2>&1
*/30 * * * *  cd ~/repository && .venv/bin/python scrape/nmbs.py     >> logs/scrape/nmbs.log     2>&1
0 6 * * 1     cd ~/repository/scrape && bash weerdataScript.sh        >> ../logs/scrape/weer.log 2>&1
0 7 * * *     curl -fsS -X POST -H "X-API-Key: $API_KEY" http://localhost:8000/dwh/refresh
```

Pas frequenties aan op datasource-policy (rate limits).

---

## 6. Operationeel

### 6.1 DWH refresh

Twee manieren:

**Via API** (productie):

```bash
curl -X POST -H "X-API-Key: $API_KEY" http://localhost:8000/dwh/refresh
```

Endpoint plaatst een lock-file (`api/logs/api/dwh_refresh.lock`) zodat parallele refreshes HTTP 409 krijgen. De lock wordt verwijderd zodra de ETL afgerond is — bij crash blijft hij liggen en moet manueel verwijderd worden.

**Direct** (debugging):

```bash
cd ~/repository
source .venv/bin/activate
python dwh/etl/main.py
```

### 6.2 Backups

`dwh/backupDWH.sh` voert binnen de SQL-Server-container een full of differential backup uit. Eerste run = full (`DWH_Full.bak`); volgende runs = differential (`DWH_Diff_<ts>.bak`).

```bash
bash ~/repository/dwh/backupDWH.sh
ls -lh ~/repository/dwh/backups/
```

Vereist een `backups`-login op de SQL-server (zie commentaar in script). Plan een dagelijkse cron en kopieer `.bak`'s offsite voor disaster recovery.

Restore (manueel):

```bash
docker exec -it sqlserver-db /opt/mssql-tools18/bin/sqlcmd \
    -S localhost -U sa -P "$DB_PASS" -C -Q "
    RESTORE DATABASE DWH FROM DISK = N'/var/opt/mssql/backup/DWH_Full.bak' WITH REPLACE, NORECOVERY;
    RESTORE DATABASE DWH FROM DISK = N'/var/opt/mssql/backup/DWH_Diff_<ts>.bak' WITH RECOVERY;"
```

### 6.3 Logs

| Component | Pad | Inhoud |
| --- | --- | --- |
| API access | `api/logs/api/access_<ts>.log` | request log per regel |
| API errors | `api/logs/api/error_<ts>.log` | warnings + uitzonderingen |
| API metrics | `api/logs/api/metrics_<ts>.log` | snapshot operatie-tellers |
| ETL | `logs/etl/main_<ts>.log` | ANSI-vrije run-output |
| Scraper | `logs/scrape/<bron>.log` | (cron-redirect) |
| SQL Server | `docker compose logs sqlserver` | engine logs |

Per categorie wordt automatisch tot `LOG_KEEP_LATEST` (default 10) bestanden bewaard.

### 6.4 Tests

```bash
# API hermetisch (geen DB nodig)
cd ~/repository/api && pytest -v

# Live DB integratietests (vereist gevulde DWH)
cd ~/repository/tests/databaseTesten/tests && pytest -v
```

`tests/utils/SanityCheck.sql` en `StorageCheck.sql` zijn ad-hoc query-helpers voor handmatige inspectie.

---

## 7. Componenten

### 7.1 DWH

Sterschema-bestanden: `sterschema/dep_starschema (2).drawio (1).png` (export) en `sterschema/dep_starschema (2).xml` (drawio source).

**Dimensies**: `DimLocation`, `DimDate`, `DimTime`, `DimTransport`, `DimDepartment`, `DimWeatherStation`, `DimNMBSStation`, `DimBlueBikeStation`, `DimEmployee`, `DimStudent`, `DimCountingPoint`.

**Facts**: `FactEmployeeTravel`, `FactStudentMobility`, `FactBlueBikeAvailability`, `FactCountings`, `FactMeteo`, `FactDepartment`, `FactNMBSArrivals`.

**SCD Type 2 op `DimEmployee.DepartementKey`** (sinds 2026-05-08). Extra kolommen `ValidFrom DATETIME2 NOT NULL`, `ValidTo DATETIME2 NULL`, `IsCurrent BIT NOT NULL`. Filtered unique index `UX_DimEmployee_EmployeeID_Current` zorgt voor één actieve versie per `EmployeeID`. ETL splitst rijen bij dept-wijziging; oude facts blijven naar de oude `EmployeeKey` wijzen → historische dept blijft bewaard. Andere employee-attributen (`Main Campus`, `LocationKey`) worden in-place ge-update (Type 1).

Volledige migratie: [`dwh/migrations/2026-05-08_dimemployee_scd2.sql`](./dwh/migrations/2026-05-08_dimemployee_scd2.sql).

### 7.2 ETL pipeline

Entry-point: `dwh/etl/main.py`.

| Stap | Script | Bron-bestand |
| --- | --- | --- |
| Seed | `seed_time_date.py` | (gegenereerd) |
| DimLocation | `etl_location.py` | `data/DimLocation.csv` |
| DimBlueBikeStation | `etl_bluebike.py` | `data/bluebike/DimBlueBikeStation.csv` |
| DimNMBSStation | `etl_nmbs.py` | `data/nmbs/DimNMBSStation.csv` |
| DimCountingPoint | `etl_countings.py` | `data/telpalen/telpalen_compleet_v4.csv` |
| DimWeatherStation | `etl_weather.py` | `data/station.csv` |
| DimTransport | `etl_transport.py` | `data/uitstoot_in_kg_CO2_per_km` |
| DimDepartment | `etl_department.py` | `data/Aantallen_per_Entiteit.csv` |
| DimEmployee | `etl_employee.py` | `data/fietsvergoedingen_personeel_HOGENT_2024_2025.csv` |
| DimStudent | `etl_student.py` | `data/vervoerStudenten.xlsx` |
| FactBlueBike | `etl_bluebike.py` | `data/bluebike/FactBlueBikeAvailability.csv` (gestaagd) |
| FactNMBS | `etl_nmbs.py` | `data/nmbs/FactNMBSArrivals.csv` (gestaagd) |
| FactCountings | `etl_countings.py` | `data/telpalen/telpalen_compleet_v4.csv` |
| FactMeteo | `etl_weather.py` | `data/weerdata/weerdata.csv` (gestaagd) |
| FactEmployeeTravel | `etl_employee.py` | `data/fietsvergoedingen_personeel_HOGENT_2024_2025.csv` |
| FactDepartment | `etl_department.py` | `data/Aantallen_per_Entiteit.csv` |
| FactStudentMobility | `etl_student.py` | `data/vervoerStudenten.xlsx` |

Engine-config staat in `db_config.py` — driver wordt automatisch gekozen (18 voor whitelisted hosts, anders 17). Connection pool gebruikt `fast_executemany=True` voor snelle bulk-inserts.

### 7.3 REST API

Volledige documentatie: [`api/README.md`](./api/README.md). Korte samenvatting:

| Methode | Pad | Auth |
| --- | --- | --- |
| GET | `/health` | nee |
| GET | `/metrics` | nee |
| GET | `/counting-points`, `…/{id}/counts`, `…/{id}/counts/range` | nee |
| GET | `/weather-stations`, `…/{id}/measurements`, `…/range` | nee |
| GET | `/bluebike-stations`, `…/availability/extremes` | nee |
| GET | `/nmbs-stations`, `…/{key}/arrivals` | nee |
| GET | `/dwh/stats` | nee |
| POST | `/dwh/refresh` | **`X-API-Key`** |
| GET | `/docs`, `/redoc`, `/openapi.json` | nee |

Foutrespons-formaat is uniform JSON envelope (`error`, `message`, `details`). Status codes: 400/401/404/409/422/503/500. Stored procs in `dwh/stored_procedures.sql` mappen 1-op-1 op endpoints.

Logging via custom middleware → drie file-categorieën (access/error/metrics) met rotatie. `MetricsMiddleware` aggregeert per route-template.

### 7.4 Scrapers

| Bron | Script | Output | Frequentie-suggestie |
| --- | --- | --- | --- |
| Blue Bike availability | `scrape/bluebike.py` | `data/bluebike/*.csv` | 15 min |
| NMBS aankomsten | `scrape/nmbs.py` | `data/nmbs/*.csv` | 30 min |
| Meteo (KMI/RMI open data) | `scrape/weerdataScript.sh` | `data/weerdata/wekelijkseWeerdata.csv` | weekly |
| Aanvullende meteo | `scrape/meteo.py` | `data/weerdata/*` | weekly |
| CO2 per km | `scrape/co2Script.py` | `data/uitstoot_in_kg_CO2_per_km` | manueel / jaarlijks |
| Telpalen-locaties | `scrape/Locatie_telpalen.ipynb` | `data/telpalen/*` | manueel |
| Fietsvergoedingen Gmail | `scrape/gmail-fietsvergoedingen-scrape.ipynb` | `data/fietsvergoedingen_…csv` | maandelijks |

OAuth-creds (`client_secret.json`, `gmail_token.json`) zijn gitignored — manueel plaatsen na lokale OAuth-flow.

### 7.5 Discord bot

`discord-bot/bot.py` is een todo-tracker die berichten uit een vast Discord-kanaal volgt. Reacties van groepsleden (🇯/🇼/🇸) markeren wie verantwoordelijk is; ✅ markeert klaar. Status-overzicht wordt naar het kanaal gepost. State (message IDs) in `data/`-volume.

Build & run via Dockerfile (zie [§ 5.10](#510-discord-bot)). Vereist DM/message_content + reaction intents in de developer portal.

### 7.6 Deliverables (ML / pandas / PowerBI)

Per groepslid één notebook in `pandas/` en één in `machine-learning/`. PowerBI-bestanden in `powerbi/<naam>/`. Ze zijn rapportage-deliverables, niet runtime-componenten.

Extra: `machine-learning/deel2/app.py` is een Streamlit-app (lokaal te draaien) die spraak-input aanvaardt, intentie classificeert en voorspellingen serveert via opgeslagen modellen in `saved_models/`.

```bash
cd machine-learning/deel2
pip install streamlit
streamlit run app.py
```

---

## 8. Configuratie-referentie

Alle runtime-configuratie via environment variables. Geen secrets in git.

### Project-root `.env` (ETL + scrapers)

| Variabele | Default | Toelichting |
| --- | --- | --- |
| `DB_USER` | `sa` | SQL-Server login |
| `DB_PASS` | — | wachtwoord, **verplicht** |
| `DB_HOST` | `localhost` | DB hostname |
| `DB_NAME` | `DWH` | databank |

### `api/.env`

| Variabele | Default | Toelichting |
| --- | --- | --- |
| `APP_NAME` | `DEPI Web API` | label |
| `ENVIRONMENT` | `dev` | vrij label voor health-check |
| `API_KEY` | `change-me` | auth voor `POST /dwh/refresh` |
| `DB_USER` / `DB_PASS` | — | SQL-Server credentials |
| `DB_HOST` / `DB_PORT` | `localhost` / `1433` | netwerkadres |
| `DB_NAME` | `DWH` | databank |
| `ODBC_DRIVER` | `ODBC Driver 18 for SQL Server` | match met `odbcinst -q -d` |
| `DB_TRUST_SERVER_CERTIFICATE` | `true` | zelf-signed cert toelaten |
| `LOG_DIR` | `logs/api` | pad (in container `/srv/logs/api`) |
| `LOG_KEEP_LATEST` | `10` | bestanden per categorie |
| `LOG_METRICS_FLUSH_SECONDS` | `60` | flush-interval |

### `discord-bot/.env`

| Variabele | Toelichting |
| --- | --- |
| `DISCORD_TOKEN` | bot-token uit developer portal |
| `CHANNEL_ID` | numerieke kanaal-ID waar bot luistert |

### `dwh/docker-compose.yml`

| Variabele | Toelichting |
| --- | --- |
| `SA_PASSWORD` | SQL-Server SA-wachtwoord (verplicht aanpassen vóór eerste start) |

---

## 9. Onderhoud & migraties

**Schemawijzigingen** (kolom toevoegen, index, etc.) gaan via een datum-geprefixt SQL-bestand in `dwh/migrations/`. Conventie:

- Filename: `YYYY-MM-DD_<korte-omschrijving>.sql`
- Idempotent: `IF COL_LENGTH(...) IS NULL`, `IF NOT EXISTS (SELECT 1 FROM sys.indexes ...)`
- In een transactie: `SET XACT_ABORT ON; BEGIN TRANSACTION; … COMMIT;`
- SET-options bovenaan: `SET QUOTED_IDENTIFIER ON; SET ANSI_NULLS ON;` (anders breken filtered indexes)
- `GO`-batches tussen ALTER's en statements die nieuwe kolommen referencen (deferred name resolution geldt niet voor kolommen)
- Sanity-check in dynamic SQL (`EXEC sp_executesql N'…';`)
- Ook updaten in `DDL.sql` zodat een verse build dezelfde eindstaat oplevert

**Stored procs**: aanpassen in `dwh/stored_procedures.sql` (idempotent script met `DROP PROCEDURE IF EXISTS`).

**Code-deploys**:

```bash
cd ~/repository
git pull
cd api && docker compose up -d --build
# bot:
cd ../discord-bot && docker build -t depi-bot . && docker restart depi-bot
```

---

## 10. Troubleshooting

| Symptoom | Diagnose | Fix |
| --- | --- | --- |
| `Can't open lib 'ODBC Driver 18 for SQL Server'` | host-side ODBC ontbreekt | install msodbcsql18 of draai via container |
| `HTTP 409` bij refresh | `dwh_refresh.lock` blijven hangen na crash | `rm api/logs/api/dwh_refresh.lock` |
| `OutOfBoundsDatetime` in ETL-log | pandas <2.2 + `9999-12-31` sentinel | upgrade pandas of vervang sentinel door `2999-12-31` |
| `CREATE INDEX failed because … QUOTED_IDENTIFIER` | filtered/computed index zonder juiste SET | voeg `SET QUOTED_IDENTIFIER ON; SET ANSI_NULLS ON;` boven het script toe |
| `Invalid column name 'IsCurrent'` direct na ALTER | hele batch gecompileerd vóór ALTER uitgevoerd | `GO` tussen ALTER en gebruik van nieuwe kolom, of `EXEC sp_executesql` |
| API trage response na rebuild | SQL-stats stale na schema-wijziging | `EXEC sp_updatestats;` |
| `Login failed for user` | wachtwoord-mismatch tussen `.env` en `dwh/docker-compose.yml` | sync beide; herstart compose |
| Scraper-timeout | externe API down of rate-limited | retry / verlaag frequentie / check status-page |

---

## 11. VM-toegang

```bash
# SSH met port-forward voor API + SQL Server
ssh -L 1433:localhost:1433 -L 8000:localhost:8000 -p <poort> user@vm.example.com
```

Daarna lokaal:

- API: http://localhost:8000/docs
- SQL: `sqlcmd -S localhost -U sa -P "$DB_PASS"` of een GUI (Azure Data Studio, DBeaver) op `localhost:1433`

VM-onderhoud (stoppen, restart):

```bash
# Stop alles
cd ~/repository/api && docker compose down
cd ~/repository/discord-bot && docker stop depi-bot
cd ~/repository/dwh && docker compose down

# Start (in volgorde — DB eerst)
cd ~/repository/dwh && docker compose up -d
cd ~/repository/api && docker compose up -d
docker start depi-bot
```
