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
