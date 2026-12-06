# Audit de Sécurité — Uptime Service (`v1.0.0-beta`)

> Conforme au CdC §3.2, §11 et AC-08 | Vérifié par [`test_security_audit.py`](../addons/upt_contract/tests/test_security_audit.py)

---

## 1. Matrice ACL & Record Rules par modèle

| Modèle | Addon | ACL Technicien | ACL Magasinier / Commercial | ACL Manager / Admin | Record Rules | Tests |
|---|---|---|---|---|---|---|
| `maintenance.equipment` | `upt_core` | R, W | R | CRUD | `upt_equipment_rule_*` + `upt_equipment_rule_manager` `[(1,'=',1)]` | `test_06`, `test_security_audit` |
| `maintenance.equipment.category` | `upt_core` | R | R | R, W, C / CRUD | Multi-société natif | `upt_core` |
| `res.company` | `upt_field_service` | Natif | Natif | Natif | Multi-société natif | `upt_field_service` |
| `upt.ticket` | `upt_helpdesk` | R, W (ses tickets) | R | CRUD | Technicien `[('technician_id','=',user.id)]` ; Manager `[(1,'=',1)]` ; Société | `test_08`, `test_security_audit` |
| `upt.ticket.stage` | `upt_helpdesk` | R | R | R, W, C / CRUD | ACL uniquement | `test_security_audit` |
| `upt.ticket.type` | `upt_helpdesk` | R | R | R, W, C / CRUD | ACL uniquement | `test_security_audit` |
| `upt.sla.policy` / `upt.sla.line` | `upt_helpdesk` | R | R | R, W, C / CRUD | ACL uniquement | `test_security_audit` |
| `upt.intervention` | `upt_field_service` | R, W (ses inter.) | R | CRUD | Technicien `[('technician_id','=',user.id)]` ; Manager `[(1,'=',1)]` ; Société | `test_07`, `test_security_audit` |
| `upt.intervention.type` | `upt_field_service` | R | R | R, W, C / CRUD | ACL uniquement | `test_security_audit` |
| `upt.intervention.line` | `upt_field_service` | CRUD (ses inter.) | R | CRUD | Technicien `[('intervention_id.technician_id','=',user.id)]` ; Manager `[(1,'=',1)]` | `test_07`, `test_security_audit` |
| `upt.contract` | `upt_contract` | R | R (Mag.) / CRUD (Com.) | CRUD | Commercial `[(1,'=',1)]` ; Manager `[(1,'=',1)]` ; Société | `test_07`, `test_security_audit` |
| `upt.contract.line` | `upt_contract` | R | R (Mag.) / CRUD (Com.) | CRUD | ACL uniquement | `test_security_audit` |
| `upt.maintenance.plan` | `upt_contract` | R | R (Mag.) / CRUD (Com.) | CRUD | ACL uniquement | `test_security_audit` |
| `upt.maintenance.schedule` | `upt_contract` | R | R (Mag.) / CRUD (Com.) | CRUD | ACL uniquement | `test_security_audit` |

*(Un utilisateur standard `base.group_user` sans aucun groupe `upt_*` obtient `AccessError` sur tous les modèles `upt.*`.)*

---

## 2. Inventaire complet des `sudo()` et `compute_sudo`

| Fichier | Ligne | Appel | Contrôle préalable | Justification |
|---|---|---|---|---|
| `addons/upt_stock/models/upt_intervention.py` | 60 | `product.sudo().with_context(...).free_qty` | Appelé depuis `action_validate` (réservé manager) | Lecture `stock.move`/`stock.quant` sans imposer `stock.group_stock_user` au manager |
| `addons/upt_stock/models/upt_intervention.py` | 115, 118 | `inter.sudo()._create_and_validate_picking` + `write({'picking_id'})` | Contrôle `group_upt_manager` dans `action_validate` et `_process_stock_movements_on_validate` | Validation du `stock.picking` natif à la validation de l'intervention |
| `addons/upt_stock/models/upt_intervention.py` | 124, 127 | `inter.sudo()._create_and_validate_picking` + `write({'return_picking_id'})` | Idem | Mouvement retour pièce défectueuse vers le stock |
| `addons/upt_stock/models/upt_intervention.py` | 137 | `inter.sudo()._get_source_warehouse()` | Contrôle `group_upt_manager` dans `action_validate` | Lecture de `stock.warehouse` société |
| `addons/upt_stock/models/upt_intervention.py` | 202, 208 | `sale.order.sudo().create` + `inter.sudo().write({'sale_order_id'})` | `group_upt_sales_user` ou `group_upt_manager` vérifié en tête de `action_create_sale_order` | Création du devis brouillon et liaison `sale_order_id` |
| `addons/upt_stock/models/upt_intervention_line.py` | 35 | `compute_sudo=True` sur `free_qty` | Lecture seule | Affichage informatif de la quantité libre sans `stock.group_stock_user` |
| `addons/upt_contract/models/upt_contract.py` | 138 | `upt.ticket.sudo()._read_group` | Champ calculé lecture seule | Décompte global du quota contrat malgré la Record Rule technicien |
| `addons/upt_contract/models/upt_ticket.py` | 31, 39 | `upt.contract.sudo().search` / `upt.ticket.sudo().search_count` | Méthode interne `_find_eligible_contract` | Détection automatique de couverture contrat et quota restant |

---

## 3. Écarts corrigés pendant l'audit (règles qui reposaient seulement sur la vue)

1. **`maintenance.equipment.action_retire` / `action_set_draft`** (`upt_core`) : bouton masqué aux non-managers en XML uniquement → garde `has_group('upt_core.group_upt_manager')` ajoutée côté serveur.
2. **`upt.ticket.action_qualify` / `action_assign` / `action_close`** (`upt_helpdesk`) : boutons réservés au manager en XML uniquement → helper `_check_manager_role()` ajouté côté serveur.
3. **`upt.intervention.action_assign`** (`upt_field_service`) & **`_process_stock_movements_on_validate`** (`upt_stock`) : garde serveur `has_group('upt_core.group_upt_manager')` ajoutée.
4. **Commentaires de justification `sudo()`** ajoutés sur `upt_contract.py` (`_compute_quota_usage`) et `upt_intervention_line.py` (`free_qty`).

---

## 4. Risques acceptés (périmètre MVP)

- **Écriture technicien sur `maintenance.equipment` (ADR-006) :** `group_upt_technician` possède `perm_write=1` sur l'équipement (nécessaire pour compteur d'heures et état), ce qui lui permet aussi en ORM de modifier d'autres champs de la fiche ; restreint par groupes sur les champs sensibles en phase ultérieure.
- **Écriture sur ticket clôturé :** verrouillée en vue (`readonly="stage_code == 'closed'"`), laissée ouverte en ORM pour les mises à jour techniques/administratives ; une restriction `write()` dédiée pourra être ajoutée après la recette.
