# Plan de Recette — Uptime Service

| ID | Addon | Scénario | Étapes | Résultat attendu | Résultat obtenu | Statut |
|---|---|---|---|---|---|---|
| REC-01 | `upt_core` | Création équipement, garantie et cohérence site | 1. Créer un équipement pour Hôtel Atlas avec site enfant et garantie 2026. 2. Tenter un site d'un autre client. | Référence `EQP/` générée, `warranty_status='valid'`, erreur bloquante sur site étranger. | | |
| REC-02 | `upt_helpdesk` | Ticket vendredi soir, SLA ouvré, réclamation AC-12 et couverture AC-11 | 1. Déclarer un ticket réclamation vendredi 20h sur un équipement sous garantie. 2. Qualifier, affecter un technicien, démarrer, résoudre. 3. Tenter de clôturer sans décision puis avec décision + note 1-5. | Échéances calculées au lundi (horaires ouvrés), couverture `Garantie` verrouillée au technicien, clôture bloquée sans décision puis validée, SLA mesuré sur `response_date`/`resolution_date`. | | |
