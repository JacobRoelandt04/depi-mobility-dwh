# syntax=docker/dockerfile:1.7
# ============================================================
# DEPI Web API — productie image
# ------------------------------------------------------------
# Bouwt op python:3.11-slim, installeert Microsoft ODBC Driver
# 18 voor SQL Server (vereist door pyodbc) en draait uvicorn.
# ============================================================

FROM python:3.11-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    DEBIAN_FRONTEND=noninteractive \
    LOG_DIR=/srv/logs/api

WORKDIR /srv

# --- ODBC Driver 18 voor SQL Server + bouwbenodigdheden ---
RUN apt-get update \
 && apt-get install -y --no-install-recommends \
        curl gnupg ca-certificates apt-transport-https \
        unixodbc unixodbc-dev gcc g++ \
 && curl -sSL https://packages.microsoft.com/keys/microsoft.asc \
        | gpg --dearmor -o /usr/share/keyrings/microsoft.gpg \
 && echo "deb [signed-by=/usr/share/keyrings/microsoft.gpg] https://packages.microsoft.com/debian/12/prod bookworm main" \
        > /etc/apt/sources.list.d/mssql-release.list \
 && apt-get update \
 && ACCEPT_EULA=Y apt-get install -y --no-install-recommends msodbcsql18 \
 && rm -rf /var/lib/apt/lists/*

# --- Python deps ---
COPY api/requirements.txt /srv/api/requirements.txt
RUN pip install --upgrade pip && pip install -r /srv/api/requirements.txt

# --- Project bestanden ---
# We kopiëren zowel de api-map als de dwh-map: de refresh-endpoint roept
# de bestaande ETL aan in `dwh/etl/`. De data/ map wordt NIET gekopieerd
# maar als volume gemount op run-time — zo blijft de image klein en zien
# we live de output van de scrapers op de host.
COPY api/   /srv/api/
COPY dwh/   /srv/dwh/

# Marker voor pyprojroot.here() zodat de ETL `/srv` als project root vindt
# (er is geen .git in de container).
RUN touch /srv/.here

# Logs en data persisteren via volume mount
VOLUME ["/srv/logs", "/srv/data"]

# Default poort
EXPOSE 8000

# Werkdirectory voor uvicorn = api/ (zo is `app.main:app` importbaar)
WORKDIR /srv/api

# Healthcheck via /health
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request,sys; \
        sys.exit(0 if urllib.request.urlopen('http://localhost:8000/health',timeout=3).status==200 else 1)"

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers"]
