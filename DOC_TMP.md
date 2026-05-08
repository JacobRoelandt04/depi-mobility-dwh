## API

  API opereert via een docker container met eigen environment

### 0 - Uitvoeren vanuit project root

```bash
cd ~/repository
```

### 1 - Stored procedures toepassen

```bash
sqlcmd -S localhost -U <DB_USER> -P '<DB_PASS>' -d DWH -C -i dwh/stored_procedures.sql
```

### 2 - env file voor API

  api key genereren - aan te passen in .env

```bash
python3 -c "import secrets; print(secrets.token_urlsafe(32))"
```

```bash
cp api/.env.example api/.env
nano api/.env
```

### 3 - Docker image builden en container runnen via compose

```bash
cd api
docker compose up -d --build
cd ..
```

### 4 - Verifieren API

  Kan zowel in ge-ssh'de terminal als in een verse host terminal indien er een ssh tunnel open is in andere terminal

```bash
curl http://localhost:8000/health
curl http://localhost:8000/counting-points
curl http://localhost:8000/counting-points/<geldig-id>/counts?period=day
```

  ssh tunnel openzetten

```bash
ssh -L 1433:localhost:1433 -L 8000:localhost:8000 -p <poort> user@vm.example.com
```

  Swagger API UI in browser

[http://localhost:8000/docs](http://localhost:8000/docs)

### 5 - Protexted endpoint verifieren - refresh (ETL pipeline) als voorbeeld

  zonder key - mag niet werken

```bash
curl -X POST http://localhost:8000/dwh/refresh
```

  met key uit stap 2 - zal werken, duurt wel even

```bash
curl -X POST -H "X-API-Key: <api-key>" http://localhost:8000/dwh/refresh
```

### 6 - handige commandos

```bash
cd api
docker compose ps                 # status
docker compose logs -f api        # tail logs
docker compose restart api        # quick restart after .env change
docker compose down               # stop + remove
docker compose up -d --build      # rebuild + redeploy after code change
```