## 1. Overzicht

Data Engineering Project I (HoGent, academiejaar 2025-2026). Dit project bouwt een data warehouse rond Belgische mobiliteit en personeels- en studentenmobiliteit van HoGent. In het project zijn volgende elementen aanwezig:

- **Scrapers** voor externe bronnen.
- **ETL pipelines** die scraped CSV's normaliseert naar dim/fact-tabellen.
- **REST API** voor _publieke_ read-endpoints en een beveiligde refresh-trigger (FastAPI).
- **ML- / pandas- / PowerBI-** analyses per groepslid.
- **Discord bot** voor Scraping en ETL status TODO.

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
                              │  REST API    │◀───────────────────────┘
                              │  api/        |  (Docker, host network)
                              └──────────────┘
                                     ▲
                                     │ HTTP
                              ┌──────┴───────┐
                              │ Eindgebruiker│  (Swagger, Streamlit, curl)
                              └──────────────┘
```

### 2.2 Datawarehouse

<img src="./sterschema/sterschema.png" width="1000">

## 3. Repository-structuur

```
.
├── api/                       FastAPI service
│   ├── app/                     core, routers, schemas
│   ├── tests/                   pytest (mocks DB)
│   ├── scripts/dump_openapi.py
│   ├── postman/                 Postman-collection
│   ├── Dockerfile + docker-compose.yml
│   └── .env.example
├── dwh/
│   ├── DDL.sql                  schema (idempotent, drops + creates)
│   ├── stored_procedures.sql    usp_* gebruikt door API
│   ├── etl/                     ETL pipeline (main.py + per-bron etl_*.py)
│   ├── docker-compose.yml       SQL Server 2025 container
│   ├── backupDWH.sh             full/diff backup helper
│   ├── unitTest.py
├── scrape/                    scrapers al dan niet op cronjobs
├── discord-bot/               Scraping en ETL status bot (Docker)
├── machine-learning/          notebooks per lid + Streamlit-app (deel2/)
├── pandas/                    pandas-analyses per lid
├── powerbi/                   PowerBI-bestanden per lid
├── sterschema/                PNG van het sterschema
├── data/                      bron- + scraped CSV's
├── tests/
│   ├── databaseTesten/         live-DB integratietests (pytest)
│   └── utils/                  SanityCheck.sql, StorageCheck.sql
├── requirements.txt           
├── README.md                  Documentatie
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
git clone git@github.com:HoGentTIN/data-engineering-project-i-2025-2026-dep-g07.git ~/repository
cd ~/repository
```

> INFO:<br>
    Het clonen van de repo op deze manier werkt enkel als de ssh key van de host toegestaan is door de repo. Omdat dit een Github Classroom repo is, hadden wij geen toegang tot de instellingen ervan. Om dat wel succesvol te clonen de eerste keer werd `gh auth` gebruikt, waarmee een teamlid met diens github account kon inloggen en op die manier zonder ssh keys toe te voegen aan de repo kon clonen.<br><br>
    Eens de initiële clone was voltooid, kon de standaart `git` commandos gebruikt worden.

### 5.2 Environment files

#TODO - meer env files

Voor veiligheidsredenen worden enkel zaken niet in de repository gepushed. Daarom bestaan er `.env` bestanden. 

In dit project moeten er drie `.env`-bestanden zijn voor correcte funtionaliteit:

```bash
# Project-root: gebruikt door ETL en scrapers
cat > .env <<'EOF'
DB_USER=depeval
DB_PASS=<wachtwoord>
DB_HOST=localhost
DB_NAME=DWH
EOF

# API
cp api/.env.example api/.env
# vul DB_PASS aan (zelfde als boven) + genereer API_KEY:
python3 -c "import secrets; print(secrets.token_urlsafe(32))"
# plak resultaat als API_KEY=… in api/.env

#TODO
# Discord bot
cp discord-bot/.env.example discord-bot/.env
# vul DISCORD_TOKEN + CHANNEL_ID
```

### 5.3 SQL Server starten

```bash
cd ~/repository/dwh
docker compose up -d
docker compose logs -f sqlserver | head -20   # verifieer "SQL Server is now ready"
```

mssql server wordt op poort 1433 gestart met een persitent volume `sqlserver_data` en een bind-mount op `./backups` voor `.bak`-bestanden.

### 5.4 DDL toepassen

Nu is er een mssql server running, maar die heeft nog geen databases of tabellen. Door de DDL toe te passen heeft de mssql server de correcte wireframe voor het project.

```bash
cd ~/repository
sqlcmd -S localhost -U sa -P "$DB_PASS" -C -i dwh/DDL.sql
```

Het script is **destructief idempotent**: bovenaan staan `DROP TABLE IF EXISTS` voor alle tabellen. Voer het dus enkel uit op een nieuwe DWH of na een bewuste reset.

### 5.5 Stored procedures

De API zal stored procedures gebruiken, dus moeten die ook teogevoegd worden aan de DWH.

```bash
sqlcmd -S localhost -U sa -P "$DB_PASS" -d DWH -C -i dwh/stored_procedures.sql
```

Dit script is wél veilig idempotent (drop + create per `usp_*`). Het gebruikt de stored procs in [§ 7.3](#73-rest-api). #TODO

### 5.6 Initiële data

`data/` bevat zowel **statische brondata** als runtime-scraper-output. Statische bestanden - o.a. `Aantallen_per_Entiteit.csv`, `DimLocation.csv`, `zipcodes_num_nl_2025.xls`, `fietsvergoedingen_personeel_HOGENT_2024_2025.csv` - zijn nodig voor de ETL.

Het is best om eerst de scraper te laten draaien om runtime-CSV's op te bouwen. Op die manier zal de eerste ETL-run succesvol verlopen:

```bash
cd ~/repository/scrape
python3 -m venv ../.venv && source ../.venv/bin/activate
pip install -r ../requirements.txt

python bluebike.py        # data/bluebike/*.csv
python nmbs.py            # data/nmbs/*.csv
bash weerdataScript.sh    # data/weerdata/wekelijkseWeerdata.csv
python co2Script.py
python meteo.py
# Locatie_telpalen.ipynb en gmail-fietsvergoedingen-scrape.ipynb manueel uitvoeren
```

> Gmail-scraper vereist een geldig OAuth-token (`scrape/gmail_token.json`) na manuele OAuth-flow.

> Van `bluebike.py`, `nmbs.py` en `meteo.py` wordt de output in een log file bijgehouden in de `log` directory in root

### 5.7 ELT eerste run

```bash
cd ~/repository
source .venv/bin/activate
python dwh/etl/main.py
```

> Elke ETL run maakt automatisch een log file in `logs/etl/`

> De ETL verwijderd alle processed CSV bestanden als ze succesvol vertaald zijn naar de DWH. Voor veiligheid krijgen CSV's die momenteel uitgelezen worden de `.prosessing` suffix. Op die manier kan een onderbroken ETL run verdergaan waar die geindigd was, zonder dataverlies

### 5.8 API container

De API maakt gebruik van een custom dockerfile waarmee die de container kan bouwen en runnen.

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

#TODO

### 5.10 Cron

#TODO

De scrapers zijn bedoeld om frequent nieuwe data op te halen. Om dit process te automatiseren zal cron gebruikt worden.

Een voorbeeld cron setup kan er zo uitzien:

```cron
*/5 * * * * cd /home/user/repository && /home/user/repository/venv/bin/python /home/user/repository/scrape/bluebike.py >

1,31 * * * * cd /home/user/repository && /home/user/repository/venv/bin/python /home/user/repository/scrape/nmbs.py

0 0 * * 0 cd /home/user/repository && /home/user/repository/venv/bin/python /home/user/repository/scrape/meteo.py

0 1 * * * /home/user/repository/dwh/backupDWH.sh >> /home/user/repository/dwh/backup.log 2>&1

0 2 * * * py /home/user/repository/dwh/etl/main.py  >> /home/user/repository/dwh/etl/fill.log 2>&1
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

### 6.2 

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

**Stershema**: zie [§ 2.2](#22-datawarehouse)

**Dimensies**: `DimLocation`, `DimDate`, `DimTime`, `DimTransport`, `DimDepartment`, `DimWeatherStation`, `DimNMBSStation`, `DimBlueBikeStation`, `DimEmployee`, `DimStudent`, `DimCountingPoint`, `DimCo2Stations`

**Facts**: `FactEmployeeTravel`, `FactStudentMobility`, `FactBlueBikeAvailability`, `FactCountings`, `FactMeteo`, `FactDepartment`, `FactNMBSArrivals`, `FactCo2Measures`.

**SCD Type 2 op `DimEmployee.DepartementKey`** (sinds 2026-05-08). Extra kolommen `ValidFrom DATETIME2 NOT NULL`, `ValidTo DATETIME2 NULL`, `IsCurrent BIT NOT NULL`. Filtered unique index `UX_DimEmployee_EmployeeID_Current` zorgt voor één actieve versie per `EmployeeID`. ETL splitst rijen bij dept-wijziging; oude facts blijven naar de oude `EmployeeKey` wijzen → historische dept blijft bewaard. Andere employee-attributen (`Main Campus`, `LocationKey`) worden in-place ge-update (Type 1).

### 7.2 ETL pipeline

#TODO - Co2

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
| CO2 per km | `scrape/co2Script.py` | `data/uitstoot_in_kg_CO2_per_km` | manueel |
| Telpalen-locaties | `scrape/Locatie_telpalen.ipynb` | `data/telpalen/*` | manueel |
| Fietsvergoedingen Gmail | `scrape/gmail-fietsvergoedingen-scrape.ipynb` | `data/fietsvergoedingen_…csv` | maandelijks |

OAuth-creds (`client_secret.json`, `gmail_token.json`) zijn gitignored - manueel plaatsen na lokale OAuth-flow.

### 7.5 Discord bot

#TODO - Status logging

### 7.6 Deliverables (ML / pandas / PowerBI)

Per groepslid één notebook in `pandas/` en één in `machine-learning/`. PowerBI-bestanden in `powerbi/<naam>/`.

`machine-learning/deel2/app.py` is een Streamlit-app (lokaal te draaien) die spraak-input aanvaardt, intentie classificeert en voorspellingen serveert via opgeslagen modellen in `saved_models/`.

```bash
cd machine-learning/deel2
pip install streamlit
streamlit run app.py
```

## 8. Configuratie-referentie

#TODO - meer .env files - doscord bot

Alle runtime-configuratie gebeurt via environment variables.

### Project-root `.env` (ETL + scrapers)

| Variabele | Default | Toelichting |
| --- | --- | --- |
| `DB_USER` | `sa` | SQL-Server login |
| `DB_PASS` | — | wachtwoord |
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

## 9. VM-toegang

#TODO -discord bot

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