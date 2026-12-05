# Architecture Technique — Uptime Service

## 1. Vue d'ensemble
Uptime Service est conçu comme un **monolithe modulaire sur Odoo 18 Community**, exécuté via Docker Compose (`odoo:18.0` + `postgres:16-alpine`).
Les modules natifs Odoo sont étendus exclusivement par **héritage** (`_inherit`), sans jamais modifier le code source standard.

## 2. Découpage modulaire et priorités

| Addon | Priorité | Version | Responsabilité | Dépendances |
|---|---|---|---|---|
| `upt_core` | P0 | `v0.1.0` | Équipements (héritage `maintenance.equipment`), catégories, garanties, sécurité (`group_upt_*`) | `base`, `contacts`, `mail`, `maintenance` |
| `upt_helpdesk` | P0 | `v0.2.0` | Tickets SAV & pannes, workflow, priorités, SLA (`resource.calendar`) | `upt_core`, `mail`, `resource` |
| `upt_field_service` | P0 | `v0.3.0` | Interventions terrain, planning, vue calendrier, bon d'intervention PDF | `upt_core`, `upt_helpdesk` |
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
- **Sécurité :** 5 groupes imbriqués (`group_upt_technician` ⊂ `group_upt_manager` ⊂ `group_upt_admin`, plus `group_upt_stock_user` et `group_upt_sales_user`), articulés avec `base.group_user` et `maintenance.group_equipment_manager`, avec ACL (`ir.model.access.csv`) et Record Rules (`ir.rule`, incluant la règle explicite `group_upt_manager`).

## 5. Architecture de `upt_helpdesk` (v0.2.0)
- **Modèles :** `upt.ticket` (chatter `mail.thread` + `mail.activity.mixin`), `upt.ticket.stage` (8 étapes avec clé technique), `upt.ticket.type` (`is_complaint`), `upt.sla.policy` (`is_default`, `calendar_id`, `at_risk_threshold`) et `upt.sla.line`.
- **Workflow contrôlé :** 8 étapes (`new` → `qualified` → `assigned` → `in_progress` → `waiting_customer`/`waiting_parts` → `resolved` → `closed`), transitions uniquement via méthodes `action_*()` (clé de contexte `upt_allow_stage_change`), Kanban non déplaçable (`records_draggable="false"`), réouverture avec `reopen_reason`.
- **SLA & couverture :** Double échéance (`sla_response_deadline`, `sla_resolution_deadline`) calculée en UTC naïf depuis `date_declared` via `resource.calendar.plan_hours` (sans pause en attente). Respect mesuré sur `response_date`/`resolution_date`. `sla_status` non stocké mais filtrable (`_search_sla_status`) + cron idempotent 15 min. Couverture (`warranty`/`billable`) stockée, calculée à `date_declared` (`is_warranty_valid_at`) et verrouillée au manager.
- **Extension équipement :** `maintenance.equipment` enrichi avec `ticket_count` et bouton intelligent « Tickets ».

## 6. Architecture de `upt_field_service` (v0.3.0)
- **Modèles :** `upt.intervention` (`INT/YYYY/XXXX`), `upt.intervention.type` (6 types configurables) et `upt.intervention.line` (prestations).
- **Workflow & intégration :** 5 états (`planned` → `assigned` → `in_progress` → `completed` → `validated`) protégés dans `write()`, validation réservée à `group_upt_manager` avec diagnostic et travaux obligatoires. Blocage de `upt.ticket.action_resolve()` tant qu'une intervention liée reste non validée.
- **Vues & rapport :** Liste, formulaire, calendrier par technicien (`planned_date`), bouton intelligent « Interventions » sur ticket, mentions légales Maroc (`company_registry` pour ICE + `upt_rc`, `upt_if`) et bon d'intervention QWeb PDF (`wkhtmltopdf`).

## 7. Architecture de `upt_stock` (v0.4.0-alpha)
- **Pièces & stock :** `upt.intervention.line` enrichi (`line_type` : prestation / pièce / retour, `product_id`, `free_qty`, `return_reason`). Contrôle de `free_qty` avant validation ; transfert unique idempotent (`picking_id`) vers « Consommation interventions », mouvement inverse (`return_picking_id`) pour les retours motivés.
- **Devis & réapprovisionnement :** Bouton « Créer un devis » (`sale.order` brouillon, TVA 20 %) réservé aux commerciaux/managers et bloqué si couverture non facturable. Règles `stock.warehouse.orderpoint` configurées en démo.

## 8. Architecture de `upt_contract` (v0.4.0)
- **Modèles :** `upt.contract` (`CTR/YYYY/XXXX`), `upt.contract.line`, `upt.maintenance.plan` et `upt.maintenance.schedule` avec contrainte SQL `unique(contract_id, equipment_id, due_date)`.
- **Préventif & couverture :** Cron quotidien idempotent générant les interventions préventives éligibles (`AC-09`). Extension de `upt.ticket` ajoutant la couverture `'contract'` avec décompte dynamique du quota et repli automatique vers `'warranty'` / `'billable'`.
