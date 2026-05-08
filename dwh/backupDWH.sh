#!/bin/bash

# Instellingen
CONTAINER_NAME="sqlserver-db"
BACKUP_DIR_ON_HOST="/home/user/repository/dwh/backups"
BACKUP_PATH_IN_CONTAINER="/var/opt/mssql/backup"
DATE=$(date +%Y%m%d_%H%M%S)

USER="backups"
USER_PASSWORD='REMOVED'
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
