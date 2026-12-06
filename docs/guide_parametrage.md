# Guide de Paramétrage — Uptime Service

Ce guide distingue ce qui se configure dans l'interface Odoo (sans code) et ce qui relève des règles métier codées.

---

## 1. Paramétrage dans l'interface Odoo

| Élément | Chemin dans l'interface | Détails configurables |
|---|---|---|
| **Catégories d'équipements** | `Uptime Service → Configuration → Catégories d'équipements` | Libellé, technicien responsable par défaut (Climatisation, Groupes froids, Groupes électrogènes, Pompes, Compresseurs). |
| **Étapes de tickets** | `Uptime Service → Configuration → Étapes de tickets` | Libellé affiché, ordre (`sequence`), repli Kanban (`fold`) ; la clé technique (`code`) reste liée au workflow. |
| **Types de tickets** | `Uptime Service → Configuration → Types de tickets` | Libellé, ordre, case `Réclamation SAV` (`is_complaint`) déclenchant l'obligation de décision (AC-12). |
| **Politiques SLA** | `Uptime Service → Configuration → Politiques SLA` | Politique par défaut (`is_default`), calendrier ouvré, seuil « À risque » (%, défaut 80 %), délais prise en charge/résolution par priorité. |
| **Calendrier ouvré** | `Paramètres → Technique → Ressources → Horaires de travail` | Plages horaires L-V, fuseau horaire (`Africa/Casablanca`), congés globaux pris en compte par `plan_hours`. |
| **Types d'intervention** | `Uptime Service → Configuration → Types d'intervention` | Libellés et séquence (Diagnostic, Réparation, Installation, Préventive, Corrective, Contrôle technique). |
| **Séquences** | `Paramètres → Technique → Séquences` *(mode développeur)* | Préfixes et padding pour `EQP/YYYY/XXXX`, `TCK/YYYY/XXXX`, `INT/YYYY/XXXX`, `CTR/YYYY/XXXX`. |
| **Mentions légales société** | `Paramètres → Sociétés → Votre société` | `ICE / Registre société` (`company_registry`), `RC` (`upt_rc`), `IF` (`upt_if`), devise `MAD`. |
| **Règles de réapprovisionnement** | `Inventaire → Opérations → Réapprovisionnement` | Quantité minimale/maximale et multiple par pièce et entrepôt (`stock.warehouse.orderpoint`). |
| **Plans préventifs** | `Uptime Service → Contrats` / `Plans préventifs` | Fréquence (`monthly`, `quarterly`, `semiannual`, `annual`), technicien attitré, délai d'anticipation (`lead_days`). |

---

## 2. Règles métier codées (non modifiables par paramétrage UI)

- **Unicité et normalisation :** unicité SQL de `serial_no`, `code` équipement, références tickets/interventions/contrats, et unicité `(contrat, équipement, date d'échéance)` des visites préventives (AC-09).
- **Cohérence référentielle :** contrainte serveur entre `site_id` et `client_id` ; cohérence client/équipement sur tickets, interventions et lignes de contrat.
- **Workflow & gardes :** transitions par boutons `action_*()` protégées dans `write()` ; technicien obligatoirement membre de `group_upt_technician` (AC-04) ; clôture impossible sans résolution ni décision SAV (AC-12) ; résolution ticket bloquée tant qu'une intervention liée reste non validée.
- **Couverture & stock :** évaluation automatique `Contrat > Garantie > Facturable` (verrouillée hors manager, AC-11) ; contrôle `free_qty` et sortie/retour stock via `stock.picking` idempotent (AC-06) ; devis bloqué sous garantie (AC-07).
