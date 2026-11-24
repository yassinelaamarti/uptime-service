# Uptime Service

Plateforme de gestion de la maintenance et du SAV d'équipements HVAC et industriels sur **Odoo 18 Community**.

## Stack technique
- Odoo 18.0 Community (`18.0-20261112`, image épinglée par digest dans `docker-compose.yml`)
- PostgreSQL 16 (Alpine)
- Docker Compose

## Démarrage rapide

1. Copier `.env.example` vers `.env` et adapter les mots de passe :
   ```bash
   cp .env.example .env
   ```
2. Démarrer les conteneurs :
   ```bash
   docker compose up -d
   ```
3. Initialiser la base `upt_dev` avec `upt_core` :
   ```bash
   docker compose exec odoo /entrypoint.sh odoo -d upt_dev -i upt_core --stop-after-init
   ```
4. Mettre à jour et lancer les tests de `upt_core` :
   ```bash
   docker compose exec odoo /entrypoint.sh odoo -d upt_dev -u upt_core --test-tags /upt_core --http-port=8079 --stop-after-init
   ```
5. Accéder à Odoo sur `http://localhost:8069`.

## Addons
- `upt_core` (`v0.1.0`) : équipements clients (héritage `maintenance.equipment`), catégories HVAC/industrielles, garanties (statut calculé stocké, vérification à date, cron d'alerte idempotent), sécurité (`group_upt_*`, ACL, Record Rules).

## Documentation
- [Rapport Phase 1](docs/phase1_rapport.md)
- [Architecture technique](docs/architecture.md)
- [Décisions d'architecture (ADR)](docs/decisions.md)
