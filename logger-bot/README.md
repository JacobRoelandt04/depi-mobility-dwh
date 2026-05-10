# DEPI Logger Bot

Discord bot voor het loggen van projectgebeurtenissen op de live VM.
Onafhankelijk van `discord-bot/` (TODO-tracker) — eigen container, eigen token,
eigen kanaal.

## Wat doet hij

Tail-driven watchers + periodieke API-polling produceren twee soorten output:

* **Onmiddellijke alerts** (gededupliceerd per `DEDUP_WINDOW_MIN`)
* **Daily digest** — één bericht per dag (default 08:00 CET)

Bronnen:

| Watcher       | Leest                                        | Detecteert                                                        |
| ------------- | -------------------------------------------- | ----------------------------------------------------------------- |
| Scrapers      | `logs/{bluebike,meteo,nmbs,co2}/*.log`       | run-uitkomst per bestand, N opeenvolgende fails, stilte > N×interval |
| API logs      | `api/logs/api/{access,error}_*.log`          | 5xx-burst, trage requests, 401-spike, 409 (refresh-conflict), restart, errors |
| API health    | HTTP `/health`, `/dwh/stats`                 | API onbereikbaar/unhealthy, dagdelta rij-counts per tabel         |
| ETL           | `logs/etl/main_*.log` + `dwh_refresh.lock`   | refresh start/finish/fail, lock vastgelopen (>10 min)              |
| Backups       | `dwh/backups/*`                              | nieuw backup-bestand                                              |

## Daily digest

Vier embeds: overzicht, scrapers (success/fail ratio + rijen + laatste run),
API (volume, top routes, traagste requests, restarts), ETL/DWH/backup
(refreshes, backup-bestanden, rij-deltas per tabel).

## Control Panel

Vastgepind bericht met persistent button view (overleeft restart). Knoppen:

| Knop          | Effect                                                     |
| ------------- | ---------------------------------------------------------- |
| Force Digest  | Post de daily digest nu                                    |
| API Stats     | Live `/metrics` snapshot                                   |
| DWH Stats     | `/dwh/stats` row counts                                    |
| Recent Errors | Tail (laatste 30 regels) van het nieuwste error-log        |
| Health        | Ping `/health`                                             |
| Scrapers      | Status per scraper voor vandaag                            |
| Test Alert    | Forceer een test-bericht (verifieert kanaal + alert path)  |
| Force Refresh | `POST /dwh/refresh` met `X-API-Key`                        |

Slash commands met dezelfde acties: `/digest`, `/apistats`, `/dwhstats`,
`/recenterrors`, `/healthcheck`, `/scraperstatus`, `/testalert`,
`/forcerefresh`.

## Setup

```bash
cd logger-bot
cp .env.example .env       # vul DISCORD_TOKEN, ALERT_CHANNEL_ID, optioneel API_KEY + GUILD_ID
docker compose up -d --build
docker compose logs -f
```

`GUILD_ID` zorgt voor instant slash-command-registratie. Globaal kan tot 1u duren.

## Lokaal draaien

```bash
pip install -r requirements.txt
export $(grep -v '^#' .env | xargs)
python bot.py
```

Pad-defaults gaan uit van `..` als project root.

## Architectuur

`bot.py` (Discord client) draait twee asyncio-tasks:

1. `_watch_loop` — tikt elke `TICK_SECONDS` (default 60s). Elke watcher leest
   nieuwe regels/files sinds laatste tik (offset bewaard in state.json), updatet
   in-memory counters, triggert direct alerts indien drempel overschreden.
2. `digest.run` — slaapt tot `DIGEST_HOUR:DIGEST_MINUTE`, post embeds, reset
   dag-counters en snapshot DWH-stats als "yesterday".

Alerts zijn gededupliceerd op key + window — één probleem genereert geen 60
berichten. Daily counters rolleren automatisch op date-key.

State persist in `data/state.json` (volume mount), zodat herstart na reboot
geen offset-replay of verloren counters geeft.

## Configuratie

Zie `.env.example`. Belangrijkste drempels:

* `SCRAPER_FAIL_ALERT_AFTER` — N opeenvolgende fails voor een scraper-alert
* `SCRAPER_SILENCE_MULT` — als geen run in (interval × N) min → alert
* `API_5XX_BURST` — N 5xx in één tick = burst-alert
* `API_SLOW_MS` — drempel voor "trage request" alert
* `DEDUP_WINDOW_MIN` — minimale tijd tussen herhaling van zelfde alert-key
