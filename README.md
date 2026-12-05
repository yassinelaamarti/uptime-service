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
- `upt_core` (`v0.1.1`) : équipements clients (héritage `maintenance.equipment`), catégories HVAC/industrielles, garanties (statut calculé stocké, vérification à date, cron d'alerte idempotent), cohérence site/client, sécurité (`group_upt_*`, ACL, Record Rules).
- `upt_helpdesk` (`v0.2.0`) : tickets SAV (`TCK/YYYY/XXXX`), workflow en 8 étapes contrôlées, types configurables (dont réclamations AC-12), couverture à la date de déclaration (AC-11), double SLA ouvré (`resource.calendar`) + cron 15 min idempotent.
- `upt_field_service` (`v0.3.0`) : interventions (`INT/YYYY/XXXX`), workflow en 5 états, planning calendrier, blocage de résolution ticket, mentions légales Maroc (ICE/RC/IF) et bon d'intervention PDF QWeb.
- `upt_stock` (`v0.4.0-alpha`) : consommation et retour de pièces sur stock natif (AC-06), contrôle `free_qty`, devis client TVA 20 % hors garantie (AC-07), seuils de réapprovisionnement en démo.
- `upt_contract` (`v0.4.0`) : contrats clients (`CTR/YYYY/XXXX`), quotas, plans et échéances préventives anti-doublons (AC-09), couverture `Contrat` sur tickets.

## Documentation
- [État d'avancement](docs/ETAT.md)
- [Cahier des charges](docs/cahier_des_charges.md)
- [Rapport Phase 1](docs/phase1_rapport.md)
- [Architecture technique](docs/architecture.md)
- [Décisions d'architecture (ADR)](docs/decisions.md)
- [Plan de recette](docs/recette.md)
