#!/bin/bash

# Instellingen
CONTAINER_NAME="sqlserver-db"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BACKUP_DIR_ON_HOST="$SCRIPT_DIR/backups"
BACKUP_PATH_IN_CONTAINER="/var/opt/mssql/backup"
DATE=$(date +%Y%m%d_%H%M%S)

USER="backups"
# Wachtwoord uit de environment, anders uit .env in de project-root
ENV_FILE="$SCRIPT_DIR/../.env"
if [ -z "$BACKUP_PASS" ] && [ -f "$ENV_FILE" ]; then
    BACKUP_PASS=$(grep -m1 '^BACKUP_PASS=' "$ENV_FILE" | cut -d= -f2-)
fi
USER_PASSWORD="${BACKUP_PASS:?BACKUP_PASS niet gezet}"
DB_NAME="DWH"

# 1. Check of de Full Backup al bestaat op de host
# Gebruik ${DB_NAME} om verwarring met _Full te voorkomen
if [ ! -f "$BACKUP_DIR_ON_HOST/${DB_NAME}_Full.bak" ]; then
    echo "Geen Full backup gevonden. Volledige backup wordt gestart voor $DB_NAME..."
    TYPE="Full"
    SQL_COMMAND="BACKUP DATABASE [$DB_NAME] TO DISK = N'$BACKUP_PATH_IN_CONTAINER/${DB_NAME}_Full.bak' WITH INIT, NAME = 'Full Backup', STATS = 10"
else
    echo "Full backup aanwezig. Partiële (Differential) backup wordt gestart voor $DB_NAME..."
    TYPE="Diff"
    SQL_COMMAND="BACKUP DATABASE [$DB_NAME] TO DISK = N'$BACKUP_PATH_IN_CONTAINER/${DB_NAME}_Diff_$DATE.bak' WITH DIFFERENTIAL, INIT, NAME = 'Differential Backup', STATS = 10"
fi

# 2. Voer het commando uit in Docker
# We gebruiken -C voor TrustServerCertificate
docker exec $CONTAINER_NAME /opt/mssql-tools18/bin/sqlcmd \
   -S localhost -U "$USER" -P "$USER_PASSWORD" -C \
   -Q "$SQL_COMMAND"

echo "Backup van type $TYPE voltooid op $DATE"
