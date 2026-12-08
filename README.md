# Uptime Service

Plateforme de gestion de la maintenance et du SAV d'équipements HVAC et industriels sur **Odoo 18 Community** (Docker Compose, PostgreSQL 16).
De l'inventaire des équipements clients jusqu'au devis et à la maintenance préventive contractuelle, chaque transition métier est contrôlée côté serveur.
L'ensemble suit une architecture modulaire en 5 addons légers sans dépendance à Odoo Enterprise.

> **English summary:** Uptime Service is an open-source Odoo 18 Community suite for HVAC and industrial equipment maintenance and after-sales service (SAV). It manages client equipment and warranties (`upt_core`), SLA-tracked helpdesk tickets on working calendars (`upt_helpdesk`), field service interventions and QWeb PDF reports (`upt_field_service`), spare-parts stock movements and VAT 20% quotes (`upt_stock`), and preventive maintenance contracts with anti-duplicate scheduling (`upt_contract`).

## Addons (`v1.0.0-beta`)

| Addon | Version | Périmètre | Dépendances |
|---|---|---|---|
| `upt_core` | `18.0.0.1.1` | Équipements (`EQP/`), garanties, cohérence client/site, groupes `group_upt_*` | `base`, `contacts`, `mail`, `maintenance` |
| `upt_helpdesk` | `18.0.0.2.0` | Tickets SAV (`TCK/`), 8 étapes contrôlées, double SLA ouvré, cron 15 min | `upt_core`, `mail`, `resource` |
| `upt_field_service` | `18.0.0.3.0` | Interventions (`INT/`), calendrier, validation, bon PDF (`ICE`, `RC`, `IF`) | `upt_core`, `upt_helpdesk` |
| `upt_stock` | `18.0.0.4.0` | Pièces consommées, contrôle `free_qty`, transferts stock, retours, devis TVA 20 % | `upt_field_service`, `stock`, `purchase`, `sale` |
| `upt_contract` | `18.0.0.4.0` | Contrats (`CTR/`), quotas, plans & échéances préventives anti-doublons (AC-09) | `upt_field_service`, `sale`, `account` |

## Démarrage rapide (5 commandes)

```bash
git clone https://github.com/yassinelaamarti/uptime-service.git && cd uptime-service
cp .env.example .env   # adapter POSTGRES_PASSWORD et ODOO_ADMIN_PASSWD
docker compose up -d
docker compose exec -T odoo /entrypoint.sh odoo -d upt_dev -i upt_core,upt_helpdesk,upt_field_service,upt_stock,upt_contract --stop-after-init
docker compose exec -T odoo /entrypoint.sh odoo -d upt_dev --load-language=fr_FR --stop-after-init
```
*(Sous Windows PowerShell, `./scripts/start.ps1 -LoadFrench` lance la stack et charge `fr_FR` ; `./scripts/start.sh --load-fr` fait l'équivalent sous Linux/macOS.)*  
Accéder ensuite à Odoo sur `http://localhost:8069` (identifiant de démonstration : `admin` / `admin` après initialisation avec données de démo).

## Tests, sauvegarde et reprise CSV

- **Suite complète de tests :**
  ```bash
  docker compose exec -T odoo /entrypoint.sh odoo -d upt_dev -u upt_core,upt_helpdesk,upt_field_service,upt_stock,upt_contract --test-tags /upt_core,/upt_helpdesk,/upt_field_service,/upt_stock,/upt_contract --http-port=8079 --stop-after-init
  ```
- **Reprise CSV idempotente :** `python scripts/import_data.py --dry-run` puis `python scripts/import_data.py` (charge `data_samples/*.csv` via XML-RPC en lisant `.env`).
- **Sauvegarde PostgreSQL :** `./scripts/backup.ps1` (Windows) ou `./scripts/backup.sh` (Linux/macOS) génère un dump horodaté dans `backups/`.

## Parcours de démonstration

1. **Équipements (`Uptime Service → Équipements`) :** consulter les équipements marocains préchargés (`Centrale VRV Daikin REYQ20U`, `Groupe Électrogène Caterpillar C15`), vérifier le statut de garantie stocké et le bouton intelligent **Tickets**.
2. **Ticket & SLA (`Uptime Service → Tickets & SAV`) :** créer un ticket de réclamation sur un équipement sous garantie ; vérifier le calcul automatique de couverture (`Garantie`) et des deux échéances SLA ouvrées (`sla_response_deadline`, `sla_resolution_deadline`).
3. **Intervention & Stock (`Uptime Service → Interventions`) :** créer une intervention, affecter un technicien, saisir diagnostic, travaux et pièces (`Quantité libre` contrôlée), puis **Valider** en responsable pour générer le transfert stock et imprimer le **Bon d'intervention** PDF (`ICE`, `RC`, `IF`).
4. **Devis & Contrats (`Contrats` / `Plans préventifs`) :** sur une intervention facturable validée, cliquer sur **Créer un devis** (`sale.order` brouillon à 20 % TVA), puis consulter un contrat actif (`CTR/`) avec ses échéances préventives générées sans doublon.

## Décisions clés, limites et feuille de route

- **Décisions d'architecture :** extension par `_inherit` de `maintenance.equipment` (`ADR-001`), groupes visibles via sous-catégories linéaires (`ADR-020`), double échéance SLA sur `resource.calendar` sans pause (`ADR-013`), sorties stock par transfert unique idempotent (`ADR-016`). Détails dans [`docs/decisions.md`](docs/decisions.md).
- **Limites connues :** pas de pause SLA en attente client/pièces (hors MVP), pas de portail client ni d'API REST en `v1.0.0-beta`, écriture technicien autorisée sur la fiche équipement (`ADR-006`).
- **Feuille de route :** `v1.0.0` après recette manuelle complète, puis `upt_portal` (P2), `upt_reporting` (P2), API REST et module d'aide au diagnostic.

## Structure du dépôt

```text
uptime-service/
├── addons/             # upt_core, upt_helpdesk, upt_field_service, upt_stock, upt_contract
├── config/odoo.conf    # Configuration Odoo 18
├── data_samples/       # Jeu d'essai CSV Maroc (clients, équipements, pièces)
├── docs/               # Cahier des charges, architecture, ADR, audit, guides, recette, img/
├── scripts/            # start.sh, start.ps1, backup.sh, backup.ps1, import_data.py
├── docker-compose.yml  # Odoo 18.0 (digest épinglé) + PostgreSQL 16 Alpine
├── LICENSE             # LGPL-3
└── .env.example
```

## Captures d'écran (`docs/img/`)

- `docs/img/01-liste-equipements.png` — Liste des équipements clients Uptime
- `docs/img/02-fiche-equipement-garantie.png` — Fiche équipement avec onglet dates et garantie
- `docs/img/03-tickets-kanban-sla.png` — Kanban / liste des tickets avec statut SLA
- `docs/img/04-fiche-ticket-sla.png` — Fiche ticket (étapes, couverture, double échéance SLA)
- `docs/img/05-calendrier-interventions.png` — Planning calendrier hebdomadaire par technicien
- `docs/img/06-intervention-bon-pdf.png` — Intervention avec pièces et bon PDF (`ICE`, `RC`, `IF`)
- `docs/img/07-devis-tva-20.png` — Devis client généré à 20 % TVA
- `docs/img/08-contrat-preventif.png` — Contrat de maintenance et échéances préventives

## Documentation publique

- [Architecture technique](docs/architecture.md) · [Schéma des données](docs/schema_donnees.md) · [Décisions d'architecture](docs/decisions.md)
- [Audit de sécurité](docs/audit_securite.md) · [Plan de recette](docs/recette.md) · [Cahier des charges](docs/cahier_des_charges.md)
- [Guide de paramétrage](docs/guide_parametrage.md) · [Guide utilisateur](docs/user_guide.md) · [Processus AS-IS / TO-BE](docs/processus_as_is_to_be.md)
