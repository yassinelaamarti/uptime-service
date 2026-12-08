#!/usr/bin/env bash
set -euo pipefail

# Démarrage de la stack Uptime Service et attente de disponibilité PostgreSQL.
ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

if [ ! -f .env ]; then
    echo "Erreur : fichier .env introuvable. Copiez .env.example vers .env." >&2
    exit 1
fi

docker compose up -d

echo "Attente que le conteneur db soit healthy..."
for _ in $(seq 1 30); do
    status="$(docker inspect -f '{{.State.Health.Status}}' upt_db 2>/dev/null || echo 'starting')"
    if [ "$status" = "healthy" ]; then
        echo "Base PostgreSQL prête (healthy). Odoo disponible sur http://localhost:${ODOO_PORT:-8069}."
        if [ "${1:-}" = "--load-fr" ]; then
            DB_NAME="${ODOO_DB_NAME:-upt_dev}"
            echo "Chargement de la langue française (fr_FR) sur ${DB_NAME}..."
            docker compose exec -T odoo /entrypoint.sh odoo -d "$DB_NAME" --load-language=fr_FR --stop-after-init
        fi
        exit 0
    fi
    sleep 2
done

echo "Délai dépassé : upt_db n'est pas healthy." >&2
exit 1
