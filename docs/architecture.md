# Architecture Technique — Uptime Service

## 1. Vue d'ensemble
Uptime Service est conçu comme un **monolithe modulaire sur Odoo 18 Community**, exécuté via Docker Compose (`odoo:18.0` + `postgres:16-alpine`).
Les modules natifs Odoo sont étendus exclusivement par **héritage** (`_inherit`), sans jamais modifier le code source standard.

## 2. Découpage modulaire et priorités

| Addon | Priorité | Version | Responsabilité | Dépendances |
|---|---|---|---|---|
| `upt_core` | P0 | `v0.1.0` | Équipements (héritage `maintenance.equipment`), catégories, garanties, sécurité (`group_upt_*`) | `base`, `contacts`, `mail`, `maintenance` |
| `upt_helpdesk` | P0 | `v0.2.0` | Tickets SAV & pannes, workflow, priorités, SLA (`resource.calendar`) | `upt_core`, `mail`, `resource` |
| `upt_field_service` | P0 | `v0.3.0` | Interventions terrain, planning, vue calendrier, bon d'intervention PDF | `upt_core`, `upt_helpdesk`, `hr` |
| `upt_stock` | P1 | `v0.4.0` | Pièces consommées, disponibilité, mouvements stock, devis/factures | `upt_field_service`, `stock`, `purchase`, `sale` |
| `upt_contract` | P1 | `v0.4.0` | Contrats de maintenance et génération préventive anti-doublons | `upt_field_service`, `sale`, `account` |
| `upt_portal` | P2 | - | Espace client (tickets, équipements) | `upt_field_service`, `portal` |
| `upt_reporting` | P2 | - | Vues d'analyse, KPIs, rapports QWeb avancés | `upt_field_service` |

## 3. Diagramme de dépendances (DAG sans cycle)

```mermaid
flowchart TD
    base["base, contacts, mail, maintenance"] --> upt_core["upt_core (P0)"]
    upt_core --> upt_helpdesk["upt_helpdesk (P0)"]
    resource["resource"] --> upt_helpdesk
    upt_core --> upt_field_service["upt_field_service (P0)"]
    upt_helpdesk --> upt_field_service
    hr["hr"] --> upt_field_service
    upt_field_service --> upt_stock["upt_stock (P1)"]
    upt_field_service --> upt_contract["upt_contract (P1)"]
    upt_field_service --> upt_portal["upt_portal (P2)"]
    upt_field_service --> upt_reporting["upt_reporting (P2)"]
```

## 4. Architecture de `upt_core` (v0.1.0)
- **Modèle étendu :** `maintenance.equipment`
  - Identification : `code` (`ir.sequence` `EQP/%(year)s/XXXX`, unique), `brand`, `model`, `serial_no` (normalisé + contrainte SQL `unique(serial_no)`).
  - Client & localisation : `client_id` (`res.partner`, distinct du fournisseur `partner_id`), `site_id` (`res.partner` enfant de `client_id`), `location` (local technique).
  - Cycle de vie : `state` (`draft`, `active`, `under_maintenance`, `out_of_service`, `retired`), `purchase_date`, `installation_date`, `commissioning_date`, `operating_hours`.
  - Garantie : `warranty_start_date`, `warranty_date` (fin de garantie), `warranty_status` (calculé stocké : `none`, `valid`, `expired`), méthode `is_warranty_valid_at(check_date)`, cron quotidien idempotent `_cron_check_warranty_expiration`.
- **Sécurité :** 5 groupes imbriqués (`group_upt_technician` ⊂ `group_upt_manager` ⊂ `group_upt_admin`, plus `group_upt_stock_user` et `group_upt_sales_user`), articulés avec `base.group_user` et `maintenance.group_equipment_manager`, avec ACL (`ir.model.access.csv`) et Record Rules (`ir.rule`).
