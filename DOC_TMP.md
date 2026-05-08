  sqlcmd -S localhost -U su -P "$DB_PASS" -d DWH -i dwh/stored_procedures.sql                                                                                                                                                                                       
  docker build -t depi-api -f api/Dockerfile .                                                                                                                                                                                                                      
  docker run -d --restart unless-stopped --env-file api/.env -p 8000:8000 -v "$(pwd)/logs:/srv/logs" --name depi-api depi-api

## API

  API opereert via een docker container met eigen environment

### 0 - uitvoeren vanuit project root

```bash
cd ~/repository
```

### 1 - stored procedures toepassen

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

### 4 - container runnen

```bash
docker run -d \
    --name depi-api \
    --restart unless-stopped \
    --network host \
    --env-file api/.env \
    -v "$(pwd)/logs:/srv/logs" \
    depi-api
```