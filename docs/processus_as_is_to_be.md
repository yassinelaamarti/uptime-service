# Processus AS-IS / TO-BE — Uptime Service

## 1. Situation avant Uptime Service (AS-IS)

| Étape | Pratiques constatées | Limites & risques |
|---|---|---|
| **Parc équipements** | Fiches dispersées dans des tableurs Excel et carnets papier ; numéros de série parfois dupliqués. | Impossible de retrouver rapidement l'historique d'un équipement ou la validité exacte de sa garantie. |
| **Demandes SAV** | Appels, e-mails et messages épars sans référence unique ni suivi de priorité. | Tickets oubliés, aucun calcul de délai ouvré (SLA), réclamations clôturées sans décision formelle. |
| **Interventions & Stock** | Comptes rendus papier, pièces prises en magasin sans contrôle préalable ni mouvement de stock tracé. | Ruptures sur site, écarts d'inventaire, pièces sous garantie facturées par erreur ou travaux facturables oubliés. |
| **Contrats préventifs** | Visites planifiées manuellement dans un agenda ; relances tardives ou doublons. | Oublis de visites contractuelles et aucune visibilité sur le quota d'interventions consommées. |

---

## 2. Processus cible avec Uptime Service (TO-BE)

```mermaid
flowchart LR
    EQ["Équipement (EQP/)<br/>Garantie + Site"] --> TCK["Ticket (TCK/)<br/>Couverture + SLA ouvré"]
    TCK --> INT["Intervention (INT/)<br/>Diagnostic + Travaux"]
    INT --> STK["Validation Manager<br/>Picking Stock (AC-06)"]
    STK --> DEV["Si Facturable :<br/>Devis TVA 20 % (AC-07)"]
    CTR["Contrat (CTR/) + Plan<br/>Cron Préventif (AC-09)"] --> INT
```

1. **Équipement centralisé (`upt_core`) :** référence automatique `EQP/YYYY/XXXX`, client propriétaire et site contrôlés, statut de garantie stocké avec alerte 30 jours avant expiration.
2. **Ticket traçable (`upt_helpdesk`) :** à la création, la couverture (`Contrat > Garantie > Facturable`) est figée à la date de déclaration et deux échéances SLA ouvrées (`resource.calendar`) sont calculées. Le workflow en 8 étapes contrôlées empêche la clôture sans résolution ni décision SAV.
3. **Intervention & stock (`upt_field_service`, `upt_stock`) :** le technicien saisit diagnostic, travaux et pièces ; à la validation responsable, `free_qty` est vérifiée, un unique transfert sort les pièces (ou réintègre les retours motivés) et le bon d'intervention PDF (ICE/RC/IF) est généré.
4. **Devis & préventif (`upt_stock`, `upt_contract`) :** les interventions facturables génèrent un devis brouillon à 20 % TVA en un clic, tandis que les contrats actifs génèrent sans doublon les visites préventives planifiées.
