# Data Engineering Project I 2025-2026

> Groepsproject aan HOGENT, hier gepubliceerd als portfolio.
> De oorspronkelijke repository stond op GitHub Classroom en is niet meer online. Voor deze publieke versie
> zijn credentials, interne HOGENT-gegevens en persoonsgegevens uit de volledige git-history verwijderd.
> Zie [§ 5.6](#56-initiële-data) voor de databestanden die daardoor ontbreken.
> De andere groepsleden zijn geanonimiseerd als `lid1` en `lid2`, ook als auteur in de git-history.

## Groepsleden

| Naam                 | GitHub username                               |
| :------------------- | :-------------------------------------------- |
| Jacob Roelandt | [JacobRoelandt04](https://github.com/JacobRoelandt04) |
| lid1 | – |
| lid2 | – |

---

## Inhoud

- [1. Overzicht](#1-overzicht)
- [2. Architectuur](#2-architectuur)
  - [2.1 Project](#21-project)
  - [2.2 Datawarehouse](#22-datawarehouse)
- [3. Repository-structuur](#3-repository-structuur)
- [4. Dependencies](#4-dependencies)
- [5. Deployment](#5-deployment)
  - [5.1 Repository clonen](#51-repository-clonen)
  - [5.2 Environment files](#52-environment-files)
  - [5.3 SQL Server starten](#53-sql-server-starten)
  - [5.4 DDL toepassen](#54-ddl-toepassen)
  - [5.5 Stored procedures](#55-stored-procedures)
  - [5.6 Initiële data](#56-initiële-data)
  - [5.7 ETL eerste run](#57-etl-eerste-run)
  - [5.8 API container](#58-api-container)
  - [5.9 Discord bot](#59-discord-bot)
  - [5.10 Cron](#510-cron)
- [6. Operationeel](#6-operationeel)
  - [6.1 DWH refresh](#61-dwh-refresh)
    - [API (productie)](#api-productie)
    - [Intern (debugging)](#intern-debugging)
    - [Restore (manueel)](#restore-manueel)
  - [6.2 DWH backups](#62-dwh-backups)
  - [6.3 Logging](#63-logging)
  - [6.4 Tests](#64-tests)
- [7. Componenten](#7-componenten)
  - [7.1 DWH](#71-dwh)
  - [7.2 ETL pipeline](#72-etl-pipeline)
  - [7.3 REST API](#73-rest-api)
  - [7.4 Scrapers](#74-scrapers)
  - [7.5 Discord bot](#75-discord-bot)
  - [7.6 Deliverables (ML / pandas / PowerBI)](#76-deliverables-ml--pandas--powerbi)
- [8. Configuratie-referentie](#8-configuratie-referentie)
  - [Project-root `.env`](#project-root-env-etl--scrapers)
  - [`api/.env`](#apienv)
  - [`logger-bot/.env`](#logger-botenv)
- [9. VM-toegang](#9-vm-toegang)

## 1. Overzicht

Data Engineering Project I (HoGent, academiejaar 2025-2026). Dit project bouwt een data warehouse rond Belgische mobiliteit en personeels- en studentenmobiliteit van HoGent. In het project zijn volgende elementen aanwezig:

- **Scrapers** voor externe bronnen.
- **ETL pipelines** die scraped CSV's normaliseert naar dim/fact-tabellen.
- **REST API** voor _publieke_ read-endpoints en een beveiligde refresh-trigger (FastAPI).
- **ML- / pandas- / PowerBI-** analyses per groepslid.
- **Discord bot** die de status van scrapers, ETL en API opvolgt (alerts + dagelijkse digest).

## 2. Architectuur

### 2.1 Project

```
┌──────────────┐    cron     ┌──────────────┐
│  Externe API │◀────────────│   Scrapers   │  (Python / bash)
│ (meteo, NMBS,│             │  scrape/     │
│  BlueBike)   │             └──────┬───────┘
└──────────────┘                    │ CSV
                                    ▼
                              ┌──────────────┐
                              │  data/       │
                              └──────┬───────┘
                                     │
                              ┌──────▼───────┐  pandas        ┌────────────────┐
                              │  ETL         │───────────────▶│  MS SQL Server │
                              │  dwh/etl/    │  pyodbc        │  DWH (Docker)  │
                              └──────┬───────┘                └────────┬───────┘
                                     │ trigger                         │
                              ┌──────▼───────┐  pyodbc                 │
                              │  REST API    │◀────────────────────────┘
                              │  api/        |  (Docker, host network)
                              └──────────────┘
                                     ▲
                                     │ HTTP
                              ┌──────┴───────┐
                              │ Eindgebruiker│  (Swagger, Streamlit, curl)
                              └──────────────┘
```

### 2.2 Datawarehouse

<img src="./sterschema/sterschema.png" width="1300">

## 3. Repository-structuur

```
.
├── api/                        FastAPI service
│   ├── app/                    core, routers, schemas
│   ├── tests/                  pytest (mocks DB)
│   ├── scripts/dump_openapi.py
│   ├── postman/                Postman-collection
│   ├── Dockerfile + docker-compose.yml
│   └── .env.example
├── dwh/
│   ├── DDL.sql                 schema (idempotent, drops + creates)
│   ├── stored_procedures.sql   usp_* gebruikt door API
│   ├── etl/                    ETL pipeline (main.py + per-bron etl_*.py)
│   ├── docker-compose.yml      SQL Server 2025 container
│   └── backupDWH.sh            full/diff backup helper
├── scrape/                     scrapers al dan niet op cronjobs
├── logger-bot/                 Scraping en ETL status bot (Docker)
├── machine-learning/           notebooks per lid + Streamlit-app (deel2/)
├── pandas/                     pandas-analyses per lid
├── powerbi/                    PowerBI-bestanden per lid
├── sterschema/                 PNG van het sterschema
├── data/                       bron- + scraped CSV's
├── tests/
│   ├── databaseTesten/         live-DB integratietests (pytest)
│   └── utils/                  SanityCheck.sql, StorageCheck.sql
├── requirements.txt           
└── README.md                   Documentatie
```

## 4. Dependencies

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

## 5. Deployment

### 5.1 Repository clonen

```bash
git clone https://github.com/JacobRoelandt04/depi-mobility-dwh.git ~/repository
cd ~/repository
```

### 5.2 Environment files

Om veiligheidsredenen staan credentials niet in de repository. Die worden ingevuld in `.env`-bestanden.

In dit project moeten er drie `.env`-bestanden zijn voor correcte functionaliteit:

```bash
# Project-root: gebruikt door ETL en scrapers
cp .env.example .env
# db credentials, BACKUP_PASS en API keys invullen

# API
cp api/.env.example api/.env
# vul DB_PASS aan (zelfde als boven) + genereer API_KEY:
python3 -c "import secrets; print(secrets.token_urlsafe(32))"
# plak resultaat als API_KEY=… in api/.env

# Discord bot
cp logger-bot/.env.example logger-bot/.env
# Guild, channel, token en API key zijn vereist
```

### 5.3 SQL Server starten

```bash
cd ~/repository
docker compose --env-file .env -f dwh/docker-compose.yml up -d
cd dwh
docker compose logs -f sqlserver | head -20   # verifieer "SQL Server is now ready"
```

mssql server wordt op poort 1433 gestart met een persistent volume `sqlserver_data` en een bind-mount op `./backups` voor `.bak`-bestanden.

### 5.4 DDL toepassen

Nu is er een mssql server running, maar die heeft nog geen databases of tabellen. Door de DDL toe te passen heeft de mssql server het correcte schema voor het project.

```bash
cd ~/repository
sqlcmd -S localhost -U sa -P "$DB_PASS" -C -i dwh/DDL.sql
```

Het script is **destructief idempotent**: bovenaan staan `DROP TABLE IF EXISTS` voor alle tabellen. Voer het dus enkel uit op een nieuwe DWH of na een bewuste reset.

### 5.5 Stored procedures

De API zal stored procedures gebruiken, dus moeten die ook toegevoegd worden aan de DWH.

```bash
sqlcmd -S localhost -U sa -P "$DB_PASS" -d DWH -C -i dwh/stored_procedures.sql
```

Dit script is wél veilig idempotent (drop + create per `usp_*`). Het gebruikt de stored procs in [§ 7.3](#73-rest-api).

### 5.6 Initiële data

`data/` bevat zowel **statische brondata** (o.a. `DimLocation.csv`, `zipcodes_num_nl_2025.xls`) als runtime-scraper-output.

Onderstaande bestanden bevatten interne of persoonsgebonden HOGENT-gegevens en zijn **niet** opgenomen in deze publieke repository. Zonder deze bestanden stopt de ETL bij de bijhorende dimensie. Wie de volledige pipeline wil draaien, plaatst zelf een bestand met dezelfde kolommen in `data/`:

| Bestand | Kolommen |
| --- | --- |
| `fietsvergoedingen_personeel_HOGENT_2024_2025.csv` (`;`) | `PersoneelsID`, `Entiteit`, `Hoofdcampus`, `Postcode of postcode groep`, `totaal aantal km`, `periode` (bv. `aug/24`), `dag 1` … `dag 31` |
| `Aantallen_per_Entiteit.csv` (`,`) | `JAAR`, `MAAND`, `Entiteit`, `aantal` |
| `vervoerStudenten.xlsx` | zie `dwh/etl/etl_student.py` |

Het is best om eerst de scraper te laten draaien om runtime-CSV's op te bouwen. Op die manier zal de eerste ETL-run succesvol verlopen:

```bash
cd ~/repository/scrape
python3 -m venv ../.venv && source ../.venv/bin/activate
pip install -r ../requirements.txt

python bluebike.py        # data/bluebike/*.csv
python nmbs.py            # data/nmbs/*.csv
python meteo.py           # data/weerdata/weerdata.csv
python co2Script.py       # data/openaq_*.{json,csv}
# Locatie_telpalen.ipynb en gmail-fietsvergoedingen-scrape.ipynb manueel uitvoeren
```

> Gmail-scraper vereist een geldig OAuth-token (`scrape/gmail_token.json`) na manuele OAuth-flow.

> Van `bluebike.py`, `nmbs.py` en `meteo.py` wordt de output in een log file bijgehouden in de `logs` directory in de project-root

### 5.7 ETL eerste run

```bash
cd ~/repository
source .venv/bin/activate
python dwh/etl/main.py
```

> Elke ETL run maakt automatisch een log file in `logs/etl/`

> De ETL verwijdert de gestaagde CSV-bestanden zodra ze succesvol in de DWH geladen zijn. Voor veiligheid krijgen CSV's die momenteel uitgelezen worden de `.processing` suffix. Op die manier kan een onderbroken ETL run verdergaan waar die geëindigd was, zonder dataverlies

### 5.8 API container

De API maakt gebruik van een eigen Dockerfile om de container te bouwen en te draaien.

```bash
cd ~/repository/api
docker compose up -d --build
```

```bash
docker compose logs -f api
```

> Zal al het verkeer live tonen

```bash
curl http://localhost:8000/health
```

> Handige test API call. Dit kan zowel van binnen de VM als vanop een andere host die een actieve ssh-tunnel heeft op poort 8000.

De API voorziet ook van een UI via Swagger. Deze kan bereikt worden via de browser op http://localhost:8000/docs als er een ssh-tunnel actief is.

### 5.9 Discord bot 

Er is een Discord logger bot in de repository. Deze bot zal periodiek verschillende statistieken over de DWH loggen.

```bash
cd logger-bot
docker compose up -d --build
docker compose logs -f
```

Op het Discord Developer Platform moeten ook enkele zaken ingesteld zijn voor een succesvolle deployment.

Meer informatie [hier](./logger-bot/README.md)

### 5.10 Cron

De scrapers en ETL pipelines zijn bedoeld om frequent nieuwe data op te halen. Om dit proces te automatiseren zal cron gebruikt worden.

Een voorbeeld cron setup kan er zo uitzien:

```cron
*/5 * * * * cd /home/user/repository && /home/user/repository/venv/bin/python /home/user/repository/scrape/bluebike.py -v
1,31 * * * * cd /home/user/repository && /home/user/repository/venv/bin/python /home/user/repository/scrape/nmbs.py
0 0 * * 0 cd /home/user/repository && /home/user/repository/venv/bin/python /home/user/repository/scrape/meteo.py
0 1 * * * /home/user/repository/dwh/backupDWH.sh >> /home/user/repository/dwh/backup.log 2>&1
0 2 * * * curl -fsS -X POST -H "X-API-Key: <api-key>" http://localhost:8000/dwh/refresh
```

cronjobs kunnen bewerkt worden met:

```bash
crontab -e
```

## 6. Operationeel

### 6.1 DWH refresh

Kan op twee manieren

#### API (productie)

```bash
curl -X POST -H "X-API-Key: $API_KEY" http://localhost:8000/dwh/refresh
```

> Endpoint plaatst een lock-file (`api/logs/api/dwh_refresh.lock`) zodat parallele refreshes HTTP 409 krijgen. De lock wordt verwijderd zodra de ETL afgerond is. Bij crashes blijft hij locked en moet die manueel verwijderd worden.

#### Intern (debugging)

```bash
cd ~/repository
source .venv/bin/activate
python dwh/etl/main.py
```

### 6.2 DWH backups

`dwh/backupDWH.sh` voert binnen de SQL-Server-container een full of differential backup uit. Eerste run = full (`DWH_Full.bak`); volgende runs = differential (`DWH_Diff_<ts>.bak`).

```bash
bash ~/repository/dwh/backupDWH.sh
ls -lh ~/repository/dwh/backups/
```

Vereist een `backups`-login op de SQL-server (zie commentaar in script). Plan een dagelijkse cron en kopieer `.bak`'s offsite voor disaster recovery.

#### Restore (manueel)

```bash
docker exec -it sqlserver-db /opt/mssql-tools18/bin/sqlcmd \
    -S localhost -U sa -P "$DB_PASS" -C -Q "
    RESTORE DATABASE DWH FROM DISK = N'/var/opt/mssql/backup/DWH_Full.bak' WITH REPLACE, NORECOVERY;
    RESTORE DATABASE DWH FROM DISK = N'/var/opt/mssql/backup/DWH_Diff_<ts>.bak' WITH RECOVERY;"
```

### 6.3 Logging

| Component | Pad | Inhoud |
| --- | --- | --- |
| API access | `api/logs/api/access_<ts>.log` | request log per regel |
| API errors | `api/logs/api/error_<ts>.log` | warnings + uitzonderingen |
| API metrics | `api/logs/api/metrics_<ts>.log` | snapshot operatie-tellers |
| ETL | `logs/etl/main_<ts>.log` | ANSI-vrije run-output |
| Scraper | `logs/scrape/<bron>/<bron>.log` | stdout |
| SQL Server | `docker compose logs sqlserver` | engine logs |

Afhankelijk van welke log worden er maar de laatste X aantal logs bewaard.

### 6.4 Tests

```bash
# API
cd ~/repository/api && pytest -v

# Live DB integratietests (vereist gevulde DWH)
cd ~/repository/tests/databaseTesten/tests && pytest -v
```

`tests/utils/SanityCheck.sql` en `tests/utils/StorageCheck.sql` zijn query-helpers voor handmatige inspectie.

## 7. Componenten

### 7.1 DWH

**Sterschema**: zie [§ 2.2](#22-datawarehouse)

**Dimensies**: `DimLocation`, `DimDate`, `DimTime`, `DimTransport`, `DimDepartment`, `DimWeatherStation`, `DimNMBSStation`, `DimBlueBikeStation`, `DimEmployee`, `DimStudent`, `DimCountingPoint`, `DimCo2Stations`

**Facts**: `FactEmployeeTravel`, `FactStudentMobility`, `FactBlueBikeAvailability`, `FactCountings`, `FactMeteo`, `FactDepartment`, `FactNMBSArrivals`, `FactCo2Measures`.

**SCD Type 2 op `DimEmployee.DepartementKey`** (sinds 2026-05-08). Extra kolommen `ValidFrom DATETIME2 NOT NULL`, `ValidTo DATETIME2 NULL`, `IsCurrent BIT NOT NULL`. Filtered unique index `UX_DimEmployee_EmployeeID_Current` zorgt voor één actieve versie per `EmployeeID`. ETL splitst rijen bij dept-wijziging; oude facts blijven naar de oude `EmployeeKey` wijzen → historische dept blijft bewaard. Andere employee-attributen (`Main Campus`, `LocationKey`) worden in-place ge-update (Type 1).

### 7.2 ETL pipeline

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

Engine-config staat in `db_config.py` — driver wordt automatisch gekozen (18 voor hostnames in `ODBC18_HOSTNAMES`, anders 17). Connection pool gebruikt `fast_executemany=True` voor snelle bulk-inserts.

> `etl_co2Stations.py` wordt niet gebruikt in `main.py` door performantie redenen en een gebrek aan systeembronnen op onze VM. Hierdoor bij een redeploy van het project zullen `DimCo2Stations` en `FactCo2Measures` leeg blijven. Het implementeren ervan is analoog aan alle andere implementaties van ETL's.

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

> Logging via custom middleware → drie file-categorieën (access/error/metrics) met rotatie. `MetricsMiddleware` aggregeert per route-template.

### 7.4 Scrapers

| Bron | Script | Output | Frequentie-suggestie |
| --- | --- | --- | --- |
| Blue Bike availability | `scrape/bluebike.py` | `data/bluebike/*.csv` | 5 min |
| NMBS aankomsten | `scrape/nmbs.py` | `data/nmbs/*.csv` | 30 min |
| Meteo (KMI/RMI open data) | `scrape/meteo.py` | `data/weerdata/*` | weekelijks |
| Luchtkwaliteit (OpenAQ) | `scrape/co2Script.py` | `data/openaq_*` | manueel |
| Telpalen-locaties | `scrape/Locatie_telpalen.ipynb` | `data/telpalen/*` | manueel |
| Fietsvergoedingen Gmail | `scrape/gmail-fietsvergoedingen-scrape.ipynb` | `data/fietsvergoedingen_…csv` | maandelijks |

OAuth-creds (`client_secret.json`, `gmail_token.json`) zijn gitignored - manueel plaatsen na lokale OAuth-flow.

### 7.5 Discord bot

Stuurt informatie in een discord server over de DWH en alle processen.

[INFO](./logger-bot/README.md)

### 7.6 Deliverables (ML / pandas / PowerBI)

Per groepslid één notebook in `pandas/` en één in `machine-learning/`. PowerBI-verslagen en -templates in `powerbi/<naam>/`; de `.pbix`-bestanden zelf zijn niet opgenomen omdat ze de personeelsgegevens uit de DWH bevatten.

`machine-learning/deel2/app.py` is een Streamlit-app (lokaal te draaien) die spraak-input aanvaardt, intentie classificeert en voorspellingen serveert via opgeslagen modellen in `saved_models/`.

```bash
cd machine-learning/deel2
pip install streamlit
streamlit run app.py
```

## 8. Configuratie-referentie

Alle runtime-configuratie gebeurt via environment variables.

### Project-root `.env` (ETL + scrapers)

| Variabele | Default | Toelichting |
| --- | --- | --- |
| `DB_USER` | `sa` | SQL-Server login |
| `DB_PASS` | — | wachtwoord |
| `DB_HOST` | `localhost` | DB hostname |
| `DB_NAME` | `DWH` | databank |
| `BACKUP_PASS` | — | wachtwoord van de `backups`-login (`dwh/backupDWH.sh`) |
| `ODBC18_HOSTNAMES` | leeg | hostnames (kommagescheiden) die ODBC Driver 18 gebruiken |
| `NOMINATIM_USER_AGENT` | `depi-student-project` | identificatie voor geocoding via Nominatim |
| `OPENAQ_API_KEY` | — | vereist door `scrape/co2Script.py` |
| `GROQ_API_KEY` | — | vereist door `machine-learning/deel2/intent.py` en de notebooks in `scrape/` |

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
| `ODBC18_HOSTNAMES` | leeg | hostname van de host invullen, zodat de ETL in de container driver 18 gebruikt |
| `DB_TRUST_SERVER_CERTIFICATE` | `true` | self-signed cert toelaten |
| `LOG_DIR` | `logs/api` | pad (in container `/srv/logs/api`) |
| `LOG_KEEP_LATEST` | `10` | bestanden per categorie |
| `LOG_METRICS_FLUSH_SECONDS` | `60` | flush-interval |

### `logger-bot/.env`

| Variabele | Toelichting |
| --- | --- |
| `DISCORD_TOKEN` | bot-token uit developer portal |
| `ALERT_CHANNEL_ID` | numerieke kanaal-ID waar bot naar stuurt |
| `CONTROL_CHANNEL_ID` | apart kanaal voor manuele commando's |
| `GUILD_ID`| ID van discord server |
| `API_BASE_URL` | voor nu localhost op poort 8000|
| `API_KEY` | zelfde key als die gegenereerd in API env file |
| `DIGEST_HOUR` | welk uur van de dag digest|
| `DIGEST_MINUTE` | welke minuut digest|
| `TZ`| tijdszone |
| `TICK_SECONDS`| watcher interval in seconden|
| `DEDUP_WINDOW_MIN` ||
| `INTERVAL_BLUEBIKE` ||
| `INTERVAL_METEO` ||
| `INTERVAL_NMBS` ||
| `INTERVAL_CO2` ||
| `SCRAPER_FAIL_ALERT_AFTER` ||
| `SCRAPER_SILENCE_MULT` ||
| `API_5XX_BURST` ||
| `API_SLOW_MS` ||

## 9. VM-toegang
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
cd ~/repository/logger-bot && docker compose stop
cd ~/repository/dwh && docker compose down

# Start (in volgorde — DB eerst)
cd ~/repository/dwh && docker compose up -d
cd ~/repository/api && docker compose up -d
cd ~/repository/logger-bot/ && docker compose start
```