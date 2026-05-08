  sqlcmd -S localhost -U su -P "$DB_PASS" -d DWH -i dwh/stored_procedures.sql                                                                                                                                                                                       
  docker build -t depi-api -f api/Dockerfile .                                                                                                                                                                                                                      
  docker run -d --restart unless-stopped --env-file api/.env -p 8000:8000 -v "$(pwd)/logs:/srv/logs" --name depi-api depi-api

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

  api key genereren

```bash
python3 -c "import secrets; print(secrets.token_urlsafe(32))"
```

```bash
cp api/.env.example api/.env
nano api/.env
```

### 3 - Docker image builden

```bash
docker build -t depi-api -f api/Dockerfile .
```

### 4 - Docker container runnen

```bash
docker run -d --name depi-api --restart unless-stopped --network host --env-file api/.env -v "$(pwd)/logs:/srv/logs" -v "$(pwd)/data:/srv/data" depi-api
```

### 5 - Verifieren API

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

### 6 - Protexted endpoint verifieren - refresh (ETL pipeline) als voorbeeld

  zonder key - mag niet werken

```bash
curl -X POST http://localhost:8000/dwh/refresh
```

  met key uit stap 2 - zal werken, duurt wel even

```bash
curl -X POST -H "X-API-Key: <api-key>" http://localhost:8000/dwh/refresh
```