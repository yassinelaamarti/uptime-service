# Uptime Service

Plateforme de gestion de la maintenance et du SAV d'équipements HVAC et industriels sur **Odoo 18 Community** (Docker Compose, PostgreSQL 16).

## Stack technique
- Odoo 18.0 Community (`18.0-20261112`, image épinglée par digest dans `docker-compose.yml`)
- PostgreSQL 16 (Alpine)
- Docker Compose

## Addons (`v1.0.0-beta`)

| Addon | Version | Périmètre | Dépendances |
|---|---|---|---|
| `upt_core` | `18.0.0.1.1` | Équipements (`EQP/`), garanties, cohérence client/site, groupes `group_upt_*` | `base`, `contacts`, `mail`, `maintenance` |
| `upt_helpdesk` | `18.0.0.2.0` | Tickets SAV (`TCK/`), 8 étapes contrôlées, double SLA ouvré, cron 15 min | `upt_core`, `mail`, `resource` |
| `upt_field_service` | `18.0.0.3.0` | Interventions (`INT/`), planning calendrier, validation, bon PDF (`ICE/RC/IF`) | `upt_core`, `upt_helpdesk` |
| `upt_stock` | `18.0.0.4.0` | Pièces consommées, contrôle `free_qty`, transferts stock, retours, devis TVA 20 % | `upt_field_service`, `stock`, `purchase`, `sale` |
| `upt_contract` | `18.0.0.4.0` | Contrats (`CTR/`), quotas, plans & échéances préventives anti-doublons (AC-09) | `upt_field_service`, `sale`, `account` |

## Installation Docker pas à pas

1. Cloner le dépôt et se placer dans le dossier du projet :
   ```bash
   git clone <url-du-depot> uptime-service
   cd uptime-service
   ```
2. Créer `.env` à partir de `.env.example` et renseigner vos mots de passe :
   ```bash
   cp .env.example .env
   ```
3. Démarrer la stack Docker (et attendre que `upt_db` soit `healthy`) :
   ```bash
   ./scripts/start.sh
   # ou : docker compose up -d
   ```
4. Initialiser la base `upt_dev` avec les 5 addons :
   ```bash
   docker compose exec -T odoo /entrypoint.sh odoo -d upt_dev -i upt_core,upt_helpdesk,upt_field_service,upt_stock,upt_contract --stop-after-init
   ```
5. Accéder à l'interface sur `http://localhost:8069`.

## Tests & Reprise de données

- Lancer la suite complète des tests automatisés :
  ```bash
  docker compose exec -T odoo /entrypoint.sh odoo -d upt_dev -u upt_core,upt_helpdesk,upt_field_service,upt_stock,upt_contract --test-tags /upt_core,/upt_helpdesk,/upt_field_service,/upt_stock,/upt_contract --http-port=8079 --stop-after-init
  ```
- Reprise CSV idempotente (simulation `--dry-run` puis import réel) :
  ```bash
  python scripts/import_data.py --dry-run
  python scripts/import_data.py
  ```
- Sauvegarde PostgreSQL :
  ```bash
  ./scripts/backup.sh
  ```

## Structure du dépôt

```text
uptime-service/
├── addons/             # upt_core, upt_helpdesk, upt_field_service, upt_stock, upt_contract
├── config/odoo.conf    # Configuration Odoo 18
├── data_samples/       # CSV réalistes Maroc (clients, équipements, pièces)
├── docs/               # Cahier des charges, architecture, ADR, recette, guides, apprendre/
├── scripts/            # start.sh, backup.sh, import_data.py
├── docker-compose.yml
├── .env.example
└── README.md
```

## Captures

*(Emplacements prêts à remplir — voir la liste dans [`docs/captures_a_faire.md`](docs/captures_a_faire.md))*

- Équipements & garanties : `docs/img/01_equipements_liste.png`
- Tickets SAV Kanban & SLA : `docs/img/02_tickets_kanban_sla.png`
- Couverture & double échéance SLA : `docs/img/03_ticket_form_couverture.png`
- Planning calendrier interventions : `docs/img/04_intervention_calendrier.png`
- Bon d'intervention PDF (ICE/RC/IF) : `docs/img/05_bon_intervention_pdf.png`
- Devis TVA 20 % & contrats préventifs : `docs/img/06_devis_et_contrat.png`

## Versions
- `v0.1.0` / `v0.1.1` : `upt_core` (équipements, garanties, sécurité, contrainte site/client)
- `v0.2.0` : `upt_helpdesk` (tickets SAV, workflow contrôlé, SLA ouvrés)
- `v0.3.0` : `upt_field_service` (interventions, calendrier, mentions légales Maroc, bon PDF)
- `v0.4.0-alpha` : `upt_stock` (pièces, transferts stock, retours, devis TVA 20 %)
- `v0.4.0` : `upt_contract` (contrats, quotas, maintenance préventive anti-doublons)
- `v1.0.0-beta` : audit sécurité, test bout en bout, reprise CSV, scripts et documentation intégrateur

## Décisions d'architecture & Documentation
- [Décisions d'architecture (ADR-001 à ADR-019)](docs/decisions.md)
- [Architecture technique](docs/architecture.md) · [Schéma des données](docs/schema_donnees.md)
- [Audit de sécurité](docs/audit_securite.md) · [Plan de recette](docs/recette.md)
- [Guide de paramétrage](docs/guide_parametrage.md) · [Guide utilisateur](docs/user_guide.md)
- [Processus AS-IS / TO-BE](docs/processus_as_is_to_be.md) · [Script vidéo démo](docs/script_demo.md)
