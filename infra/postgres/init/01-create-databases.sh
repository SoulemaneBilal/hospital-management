#!/bin/bash
# Exécuté une seule fois par l'image postgres, à l'initialisation du volume.
# Crée la base applicative (FastAPI) et la base HAPI FHIR avec des utilisateurs dédiés.
set -euo pipefail

create_db() {
  local db=$1 user=$2 pass=$3
  echo "Création de la base '$db' (propriétaire '$user')"
  psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname postgres <<-EOSQL
    CREATE USER "$user" WITH PASSWORD '$pass';
    CREATE DATABASE "$db" OWNER "$user";
EOSQL
}

create_db "$APP_DB_NAME"  "$APP_DB_USER"  "$APP_DB_PASSWORD"
create_db "$HAPI_DB_NAME" "$HAPI_DB_USER" "$HAPI_DB_PASSWORD"
