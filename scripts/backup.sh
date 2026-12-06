#!/usr/bin/env bash
set -euo pipefail

# Sauvegarde PostgreSQL horodatée dans backups/ (sans aucun secret en dur).
ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

if [ ! -f .env ]; then
    echo "Erreur : fichier .env introuvable." >&2
    exit 1
fi

set -a
# shellcheck disable=SC1091
source .env
set +a

DB_NAME="${1:-${ODOO_DB_NAME:-upt_dev}}"
DB_USER="${POSTGRES_USER:-odoo}"
BACKUP_DIR="$ROOT_DIR/backups"
mkdir -p "$BACKUP_DIR"

STAMP="$(date +%Y%m%d_%H%M%S)"
OUT_FILE="$BACKUP_DIR/${DB_NAME}_${STAMP}.sql.gz"

docker compose exec -T -e PGPASSWORD="${POSTGRES_PASSWORD:-}" db \
    pg_dump -U "$DB_USER" -d "$DB_NAME" --no-owner --no-privileges | gzip > "$OUT_FILE"

echo "Sauvegarde terminée : $OUT_FILE"
