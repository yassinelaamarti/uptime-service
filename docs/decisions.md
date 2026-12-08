# Décisions d'Architecture (ADR) — Uptime Service

Ce document consigne les choix techniques structurants pris face aux modules natifs Odoo 18 Community et à l'écosystème OCA.

---

## ADR-001 : Héritage de `maintenance.equipment` plutôt qu'un modèle ex nihilo
- **Contexte :** Le module natif `maintenance` fournit déjà `maintenance.equipment` avec le chatter (`mail.thread`, `mail.activity.mixin`), les catégories (`maintenance.equipment.category`), le numéro de série (`serial_no`), la localisation et `warranty_date`.
- **Décision :** Étendre `maintenance.equipment` par `_inherit` dans `upt_core` plutôt que créer un modèle `upt.equipment` indépendant.
- **Conséquences :**
  - Réutilisation immédiate du chatter, des vues Kanban/Recherche et des catégories natives.
  - Distinction explicite entre le fournisseur natif (`partner_id`) et le client propriétaire (`client_id`).
  - **Sort de `effective_date` :** Le champ natif `effective_date` (issu de `maintenance.mixin`, `required=True`, valeur par défaut `today`) est **conservé tel quel** car il sert de base au calcul natif du MTBF (*Mean Time Between Failure*). Un champ distinct `commissioning_date` est ajouté pour tracer la date réelle de mise en service chez le client.

## ADR-002 : Addons sur mesure vs Odoo Enterprise / OCA
- **Contexte :** Odoo Enterprise propose *Helpdesk* et *Field Service* (non disponibles en Community). L'OCA propose `helpdesk_mgmt` et `fieldservice`.
- **Décision :** Développer des addons sur mesure légers (`upt_helpdesk`, `upt_field_service`) adaptés au métier HVAC/SAV.
- **Limites assumées :** Moins de fonctionnalités génériques prêtes à l'emploi que l'OCA (ex. gestion multi-équipe avancée ou portail natif complet), mais un modèle de données maîtrisé, sans dépendances externes lourdes, et idéal pour le périmètre MVP.

## ADR-003 : Exclusion de `stock` dans `upt_core`
- **Contexte :** Le cahier des charges évoque `stock` dans `upt_core` « si les produits sont référencés ».
- **Décision :** Ne pas inclure `stock` dans le `depends` de `upt_core` ; le reporter à `upt_stock` (P1).
- **Justification :** En `v0.1.0`, `upt_core` ne référence ni `product.product` ni `stock.lot`. Garder `depends = ['base', 'contacts', 'mail', 'maintenance']` allège l'installation et respecte le découpage P0/P1.

## ADR-004 : Réutilisation de `warranty_date` et unicité de `serial_no`
- **Décision 1 (Garantie) :** Réutiliser `warranty_date` natif comme date de fin de garantie, ajouter `warranty_start_date`, calculer et stocker `warranty_status` (rafraîchi par un cron quotidien idempotent).
- **Décision 2 (`serial_no`) :** Conserver l'unicité globale de `serial_no` en redéfinissant la contrainte SQL sous le même nom `'serial_no'` (remplacement propre de la contrainte native sans doublon en base) et en normalisant les chaînes vides/espaces vers `False`.

## ADR-005 : Report des mentions légales Maroc (ICE, RC, IF)
- **Décision :** Ne pas ajouter les champs ICE, RC, IF dans `upt_core`. Ils seront traités dans `upt_field_service` / rapports PDF après vérification des champs natifs existants (`vat`, `company_registry`, `l10n_ma`).

## ADR-006 : Hiérarchie des groupes de sécurité dès `upt_core`
- **Décision :** Définir les 5 groupes `group_upt_*` dès `upt_core` avec imbrication (`group_upt_technician` ⊂ `group_upt_manager` ⊂ `group_upt_admin`) et articulation explicite avec `base.group_user` et `maintenance.group_equipment_manager`, afin d'offrir un socle uniforme à tous les futurs addons.
- **Risque accepté (v0.1.x / v0.2.0) :** `group_upt_technician` dispose du droit `perm_write=1` sur `maintenance.equipment`, ce qui lui permet techniquement de modifier tous les champs d'un équipement (y compris `client_id` ou les dates de garantie) via l'ORM ou l'interface. Ce comportement est accepté pour le MVP afin de ne pas bloquer la mise à jour terrain (compteur d'heures, état, localisation) et pourra être restreint par groupes sur les champs sensibles en version ultérieure.

## ADR-007 : Stratégie Git — branche unique `main` et versions par tags
- **Contexte :** À partir de la v0.2.0, le développement en mono-développeur/binôme avec cycle court rend la gestion multi-branches (`main` + `develop`) source de frictions inutiles.
- **Décision :** Tout le travail s'effectue directement sur la branche unique `main`. Aucune autre branche (`develop`, `feature/*`, `fix/*`) n'est créée. Les versions livrées sont marquées par des tags Git (`v0.1.0`, `v0.2.0`, etc.) sur un état propre et testé de `main`.

## ADR-008 : Transitions d'étapes contrôlées par méthodes (`upt_helpdesk`)
- **Contexte :** Le CdC §4.2 impose des transitions contrôlées (technicien obligatoire à l'affectation, motif à la réouverture, résolution et décision SAV à la clôture).
- **Décision :** Glisser-déposer Kanban désactivé (`records_draggable="false"`), statusbar non cliquable, transitions uniquement via méthodes `action_*()` autorisées par clé de contexte `upt_allow_stage_change` dans `write()`.

## ADR-009 : `sla_status` non stocké mais filtrable, alertes par cron idempotent
- **Contexte :** Le statut SLA (`ok`, `at_risk`, `late`, `met`, `breached`) dépend de l'heure courante pour les tickets ouverts.
- **Décision :** Champ calculé `store=False` pour rester exact à l'instant T, complété par `_search_sla_status` pour les filtres « À risque » (seuil % configurable, défaut 80 %) et « En retard ». Un cron toutes les 15 min alerte de façon idempotente via `at_risk_notified` et `late_notified` (remis à zéro en cas de recalcul d'échéance). Notifications internes via `message_post` (aucun serveur SMTP configuré en dev).

## ADR-010 : Type de ticket modélisé en `upt.ticket.type`
- **Contexte :** Le CdC §4.2 demande un type configurable incluant la réclamation client.
- **Décision :** Modèle `upt.ticket.type` (8 entrées de config) avec drapeau `is_complaint` pour appliquer AC-12 sans coder les libellés en dur.

## ADR-011 : Couverture stockée évaluée à `date_declared` (`contract` reporté)
- **Contexte :** La couverture d'un ticket ne doit pas changer rétroactivement si la garantie de l'équipement expire ensuite ; `upt_contract` n'existe pas encore en `v0.2.0`.
- **Décision :** `coverage` (`warranty` / `billable`) est `compute` + `store=True` + `readonly=False`, dépendant uniquement de `(equipment_id, date_declared)` via `equipment.is_warranty_valid_at(date_declared)`. Modification manuelle restreinte à `group_upt_manager` dans `write()`. Point d'extension `_selection_coverage` / `_get_coverage_value` prévu pour `upt_contract`.

## ADR-012 : Contrainte serveur `site_id` / `client_id` dans `upt_core`
- **Contexte :** En `v0.1.0`, seul un `@api.onchange` protégeait `site_id`.
- **Décision :** Contrainte `@api.constrains('site_id', 'client_id')` ajoutée dans `upt_core` `v0.1.1` : `site_id` doit être un contact enfant de `client_id` ou `client_id` lui-même.

## ADR-013 : Deux échéances SLA depuis `date_declared`, sans pause en attente
- **Décision :** Calculer `sla_response_deadline` et `sla_resolution_deadline` en heures ouvrées (`resource.calendar.plan_hours`) depuis `date_declared` (création et changement de priorité : un ticket ancien peut devenir immédiatement `late`, comportement voulu). Le respect du SLA est évalué avec `response_date` et `resolution_date` (pas `close_date`). Pas de pause SLA sur `waiting_customer` / `waiting_parts` (hors MVP, CdC §2.5).

## ADR-014 : Exclusion de `hr` dans `upt_field_service`
- **Contexte :** Le CdC §5.1 liste `hr` comme dépendance indicative de `upt_field_service`.
- **Décision :** `depends = ['upt_core', 'upt_helpdesk']` sans `hr`. Les techniciens sont des `res.users` appartenant à `upt_core.group_upt_technician` ; aucun champ `hr.employee` n'est requis au MVP.

## ADR-015 : Mentions légales Maroc sur `res.company` sans doublon `l10n_ma`
- **Contexte :** Le bon d'intervention exige ICE, RC et IF (CdC §1.5). Après inspection de `base` et `l10n_ma` dans l'image 18.0, `l10n_ma` réutilise `res.company.company_registry` comme ICE (et dépend de `account`, non installé en `v0.3.0`).
- **Décision :** Réutiliser `company_registry` pour l'ICE (sans créer de doublon) et ajouter uniquement `upt_rc` et `upt_if` sur `res.company`. Les mentions sont affichées sur le bon d'intervention PDF QWeb.

## ADR-016 : Consommation stock par transfert unique vers emplacement virtuel dédié (`upt_stock`)
- **Contexte :** Les interventions doivent décrémenter le stock natif sans jamais modifier les quantités directement en base (CdC §4.6).
- **Décision :** Créer en données un emplacement virtuel `Consommation interventions` (`usage='inventory'`). Lors de `action_validate()`, un unique `stock.picking` idempotent (`picking_id`) transfère les pièces consommées depuis l'entrepôt après contrôle de `free_qty`, et un transfert retour (`return_picking_id`) réintègre les pièces défectueuses avec motif obligatoire. Les appels `sudo()` sont encadrés par un contrôle de rôle préalable et documentés.
- **Facturation :** La création de facture directe depuis l'intervention est reportée après création du devis (`sale.order` brouillon avec TVA 20 %, validé par le commercial/comptable selon CdC §4.7). HORS CDC : génération automatique de commande d'achat depuis une intervention (non implémentée, gérée par `stock.warehouse.orderpoint` natifs).

## ADR-017 : Priorité de couverture contrat et anti-doublon préventif (`upt_contract`)
- **Décision :** Lorsqu'un équipement est couvert à `date_declared` par un contrat actif de type `preventive_corrective` disposant d'un quota restant (`used < included_interventions`), la couverture du ticket passe à `contract` (décompte automatique du quota). Les contrats `preventive` ne couvrent que les visites planifiées. À épuisement du quota, la couverture retombe sur `warranty` puis `billable`. L'unicité des visites préventives (AC-09) repose sur une contrainte SQL `(contract_id, equipment_id, due_date)` et un cron idempotent. HORS CDC : facturation récurrente automatique des contrats (non demandée au MVP).

## ADR-018 : Gardes serveur systématiques sur les actions sensibles (`audit_securite`)
- **Décision :** Chaque transition réservée au responsable (`action_retire`/`action_set_draft` équipement, `action_qualify`/`action_assign`/`action_close` ticket, `action_assign` intervention, `_process_stock_movements_on_validate`) est contrôlée côté serveur via `has_group('upt_core.group_upt_manager')` et testée dans `test_security_audit.py`.

## ADR-019 : Reprise CSV autonome via XML-RPC (`scripts/import_data.py`)
- **Décision :** Import en bibliothèque standard Python uniquement (`csv`, `xmlrpc.client`, `argparse`) avec déduplication par nom normalisé (client), `default_code` (pièce) et `serial_no` (équipement), mode `--dry-run` et rapport d'erreurs `import_report.csv` tolérant aux pannes par ligne.

## ADR-020 : Visibilité des groupes Uptime sur le formulaire utilisateur et filtrage des équipements démo natifs
- **Décision 1 (Groupes UI) :** Odoo masque hors mode développeur les catégories non linéaires (cases à cocher). Une catégorie racine « Uptime Service » porte donc 3 sous-catégories linéaires (`Maintenance & SAV` pour technicien ⊂ responsable ⊂ admin, `Stock SAV` pour magasinier, `Ventes & Contrats SAV` pour commercial) afin d'exposer les 5 rôles en listes déroulantes sans mode développeur.
- **Décision 2 (Équipements natifs) :** Ajout du filtre par défaut `clients_only` (`[('client_id', '!=', False)]`) sur l'action `upt_core.upt_equipment_action` pour masquer les équipements de démo IT natifs (`maintenance`) sans altérer leurs données.
