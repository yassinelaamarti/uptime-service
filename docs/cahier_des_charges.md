# Cahier des charges – Uptime Service

**Plateforme de gestion de la maintenance et du SAV d'équipements HVAC et industriels sur Odoo 18 Community**

Porteur du projet : Yassine Laamarti · Version 3.0 · 24 novembre 2026 · Projet personnel / portfolio

## 1. Vision et objectifs

### 1.1 Présentation

Uptime Service est une solution Odoo modulaire destinée aux entreprises qui installent, entretiennent et réparent des équipements chez leurs clients (hôtels, usines, cliniques, commerces). Elle couvre la maintenance préventive et corrective ainsi que le service après-vente (SAV) : réclamations, demandes sous garantie et retours de pièces. L'objectif métier est de maximiser la disponibilité (uptime) des équipements de chaque client, tout en maîtrisant les délais, les coûts et les stocks de pièces.

| Paramètre | Choix retenu |
|---|---|
| Nom du projet | Uptime Service |
| Version ERP | Odoo 18 Community (Docker) |
| Secteur cible | Maintenance d'équipements HVAC et industriels : climatisation, groupes froids, groupes électrogènes, pompes, compresseurs |
| Périmètre | Équipements et numéros de série, maintenance préventive et corrective, interventions chez les clients, SAV et réclamations, pièces de rechange et stock, contrats de maintenance et garanties |
| Durée | 5 semaines de développement (28 novembre – 1er janvier), puis extensions en parallèle du PFE |
| Préfixe technique | `upt_` |
| Dépôt | `uptime-service` |
| Intelligence artificielle | Phase ultérieure, après stabilisation du MVP |

### 1.2 Problématique

- Les équipements, leurs numéros de série et leurs historiques sont dispersés entre des tableurs, des e-mails et des carnets papier.
- Les garanties et les contrats ne sont pas vérifiés au moment de la demande d'intervention, et les réclamations SAV (retours, pièces défectueuses) sont traitées au cas par cas.
- Les visites préventives sont oubliées ou planifiées à la main.
- Les techniciens partent sans savoir si les pièces nécessaires sont disponibles.
- Les responsables n'ont pas d'indicateurs fiables sur les délais, les coûts et les pannes récurrentes.

### 1.3 Objectifs

1. Centraliser les équipements, les clients, les sites et les historiques techniques.
2. Gérer les demandes d'intervention et de SAV (tickets : panne, réclamation, retour), leurs priorités et leurs délais (SLA).
3. Planifier et suivre les interventions correctives et préventives des techniciens.
4. Gérer les garanties et les contrats de maintenance, avec vérification automatique de la couverture (garantie, contrat ou facturable) et génération des visites sans doublons.
5. Relier la consommation de pièces aux mouvements de stock Odoo.
6. Relier les prestations facturables aux devis et factures Odoo.
7. Fournir des rapports PDF et des vues d'analyse (pannes, coûts, respect des SLA).

### 1.4 Positionnement

Le noyau est configurable (catégories, types d'incident, SLA, plans de maintenance). Les règles propres à un équipement (par exemple le contrôle des fluides frigorigènes pour le HVAC) sont isolées dans la configuration et les données de démonstration, jamais codées en dur.

Principe directeur : livrer un parcours complet et fiable plutôt qu'un grand nombre de fonctionnalités.

### 1.5 Adaptations locales (Maroc)

- Devise MAD et TVA à 20 % dans les devis et factures de démonstration.
- Mentions légales (ICE, RC, IF) sur le bon d'intervention et la fiche équipement.
- Interface, rapports et libellés en français ; documentation technique en français ou en anglais, de façon cohérente.
- Données de démonstration réalistes : clients (hôtel, clinique, usine, supermarché), sites, équipements, pièces et techniciens.

## 2. Périmètre et priorités

### 2.1 Applications natives réutilisées

Point de vigilance : ne déclarer dans `depends` que des modules réellement présents dans l'installation Community. Un addon qui dépend d'un module absent ne s'installe pas. Vérifier la liste des modules disponibles dès le jour 1.

| Module natif | Utilisation | Note |
|---|---|---|
| `base`, `contacts` | Clients, sites, contacts | |
| `mail` | Chatter, activités, notifications | |
| `maintenance` | Équipements et demandes de maintenance | À vérifier dans l'installation 18.0 |
| `stock` | Pièces, emplacements, mouvements | |
| `purchase` | Réapprovisionnement | |
| `sale` | Devis des prestations facturables | |
| `account` | Factures | Comptabilité simplifiée en Community |
| `hr` | Techniciens | Selon besoin |
| `resource` | Calendrier ouvré pour les SLA | |
| `portal` | Espace client | Phase ultérieure |

### 2.2 Fonctionnalités développées sur mesure

| Fonctionnalité | Approche Community |
|---|---|
| Équipement client, garantie, état | Extension de `maintenance.equipment` par héritage |
| Tickets d'intervention | Addon personnalisé (pas de dépendance à Helpdesk Enterprise) |
| SLA | Règles configurables avec `resource.calendar` |
| Interventions terrain | Addon personnalisé (alternative légère à Field Service) |
| Contrats et visites préventives | Addon personnalisé avec génération planifiée antidoublons |
| Rapports | Rapports QWeb, vues graph et pivot natives |

### 2.3 Positionnement par rapport au natif et à l'OCA

`maintenance.request` du module natif gère déjà des demandes préventives récurrentes simples. Uptime Service apporte en plus : le contrat (couverture, quota de visites, conditions tarifaires), la garantie vérifiée automatiquement, le SLA et le lien stock/facturation.

L'OCA propose des modules `helpdesk_mgmt` et `fieldservice`. Le projet les remplace par des addons plus légers, à but d'apprentissage et de démonstration. Les limites de ce choix sont documentées dans `docs/decisions.md`.

### 2.4 Priorités de livraison

| Niveau | Contenu | Échéance |
|---|---|---|
| P0 – MVP | `upt_core`, `upt_helpdesk`, `upt_field_service` | Semaines 1 à 3 |
| P1 | `upt_stock` (pièces, devis, facture), `upt_contract` (contrats et préventif) | Semaine 4 |
| P1 – Implémentation | Recette, reprise de données, guide de paramétrage, démo | Semaine 5 |
| P2 | Portail client, reporting avancé | Après le démarrage du PFE |
| Bonus | API REST, dashboard OWL, module IA | Si le temps le permet |

### 2.5 Hors périmètre

- Applications Enterprise (Helpdesk, Field Service, Planning avancé, Studio).
- Application mobile native et signature électronique (à étudier plus tard).
- Gestion des jours fériés et des pauses pour le SLA dans le MVP (le calendrier de travail standard suffit).
- Exécution automatique de décisions techniques ou financières par une IA.

## 3. Acteurs et sécurité

| Acteur | Responsabilités |
|---|---|
| Administrateur | Configuration globale, utilisateurs, sécurité |
| Responsable maintenance et SAV | Supervision des tickets, priorités, planning |
| Technicien | Diagnostic, intervention, compte rendu |
| Magasinier | Disponibilité et consommation des pièces |
| Commercial | Devis et contrats |
| Comptable | Facturation et suivi |
| Client (phase ultérieure) | Déclaration et suivi via le portail |

### 3.1 Groupes de sécurité

- `group_upt_admin` : administration complète.
- `group_upt_manager` : supervision métier.
- `group_upt_technician` : accès aux interventions qui lui sont assignées.
- `group_upt_stock_user` : opérations de stock autorisées.
- `group_upt_sales_user` : devis et contrats.

### 3.2 Exigences

- ACL dans `ir.model.access.csv` pour chaque modèle.
- Record Rules : un technicien ne voit que ses interventions ; un client (portail) ne voit que ses données.
- Le masquage d'un menu n'est pas une mesure de sécurité.
- Chaque utilisation de `sudo()` est limitée et justifiée par écrit.
- Aucun secret ni fichier `.env` dans Git.

## 4. Spécifications fonctionnelles

### 4.1 Équipements

Chaque équipement possède une fiche individuelle (extension de `maintenance.equipment`).

Fonctions : créer, modifier, archiver, consulter l'historique (tickets, interventions, pièces), vérifier la garantie à une date donnée, alerter avant son expiration (action planifiée).

| Champ | Description |
|---|---|
| Référence interne | Unique, générée par `ir.sequence` |
| Catégorie | Configurable : climatisation, groupe froid, groupe électrogène, pompe, compresseur |
| Marque et modèle | Informations constructeur |
| Numéro de série | Réutilise le champ natif si présent ; contrainte d'unicité adaptée |
| Client propriétaire | Champ dédié, distinct du fournisseur natif (à vérifier dans le code 18.0) |
| Site / emplacement | Adresse ou local chez le client |
| Dates | Achat, installation, mise en service |
| Garantie | Début, fin, statut calculé (valide, expirée, sans garantie) |
| Compteurs | Heures de fonctionnement (utile pour groupes électrogènes et compresseurs) |
| État | Draft, Active, Under Maintenance, Out of Service, Retired |

### 4.2 Tickets d'intervention

Le ticket représente une demande de dépannage ou de visite.

- Référence unique, client, équipement, date de déclaration, description, pièces jointes.
- Type configurable : panne, dépannage urgent, maintenance, installation, réclamation client, retour de pièce, demande sous garantie, information.
- Priorité, responsable, technicien, échéance SLA.
- Historique des échanges via le chatter.

Workflow : New → Qualified → Assigned → In Progress → Waiting Customer / Parts → Resolved → Closed.

Chaque transition est contrôlée. Exemple : un ticket ne peut pas être clôturé sans résolution renseignée.

### 4.3 SLA

Valeurs illustratives et configurables.

| Priorité | Prise en charge cible | Résolution cible |
|---|---|---|
| Critique (arrêt de production, panne de groupe électrogène) | 1 h | 4 h |
| Haute | 2 h | 8 h |
| Normale | 4 h | 24 h |
| Basse | 8 h | 72 h |

- Échéances calculées à la création et au changement de priorité, avec le calendrier de travail (`resource.calendar`) pour éviter des échéances absurdes (ticket créé le vendredi soir).
- Identification des tickets proches du dépassement ou en retard, notifications et escalade.
- Mesure du respect des SLA par période, priorité et équipement.

### 4.4 Interventions

Une intervention est une opération technique chez le client ou en atelier.

- Numéro, ticket associé, équipement, technicien, type (diagnostic, réparation, installation, préventive, corrective, contrôle technique).
- Date planifiée, début, fin, temps passé, lieu.
- Diagnostic, travaux réalisés, pièces utilisées, coût.
- Vue calendrier pour le planning des techniciens.
- Bon d'intervention en PDF (QWeb) avec mentions légales, validé par un responsable.

Workflow : Planned → Assigned → In Progress → Completed → Validated.

### 4.5 Garanties et contrats de maintenance

- Garantie : période de couverture, conditions, équipement concerné, statut de validité.
- Contrat : client, équipements couverts, dates, type de couverture (préventif seul, préventif et correctif), nombre d'interventions incluses, fréquence des visites, conditions tarifaires.
- Préventif : exemple : un hôtel possède 12 splits et 2 groupes froids couverts par un contrat annuel avec deux visites par an. Le système génère les échéances correspondantes sans doublons, même si l'action planifiée s'exécute plusieurs fois.

### 4.6 Pièces de rechange et stock

- Produits et mouvements du module stock natif.
- Ajout des pièces consommées à une intervention, avec vérification de la disponibilité.
- Consommation enregistrée par les opérations de stock d'Odoo.
- Seuils de réapprovisionnement et achats associés.
- Règle : jamais de modification directe des quantités en base de données.

### 4.7 Facturation

Distinguer une intervention couverte par la garantie, couverte par un contrat ou facturable. Permettre la création d'un devis depuis l'intervention, puis la facture via les flux Odoo. La validation financière reste sous le contrôle des utilisateurs autorisés.

### 4.8 SAV : règles de couverture

Le SAV utilise les mêmes tickets et interventions que la maintenance : seule la règle de couverture change.

| Cas | Couverture détectée | Traitement |
|---|---|---|
| Équipement sous garantie, panne d'origine | Garantie | Intervention non facturée ; pièces sorties du stock et imputées à la garantie |
| Équipement sous contrat actif, visite incluse | Contrat | Intervention décomptée du quota du contrat |
| Hors garantie et hors contrat | Facturable | Devis généré depuis l'intervention, puis facture |
| Garantie expirée depuis moins de 30 jours (paramétrable) | Geste commercial possible | Validation par le responsable SAV |

- Réclamation SAV : motif, gravité et décision (réparation, remplacement ou refus motivé) obligatoires avant clôture.
- Retour de pièce : la pièce défectueuse revient en stock avec un motif ; la pièce de remplacement est sortie du stock.
- Satisfaction : note de 1 à 5 saisie à la clôture du ticket, reprise dans le reporting.
- Historique SAV : consultable depuis la fiche équipement et par numéro de série.

Critères d'acceptation SAV :

- AC-11 : la couverture (garantie, contrat ou facturable) est déterminée automatiquement ; seul le responsable peut la modifier.
- AC-12 : une réclamation SAV ne peut pas être clôturée sans décision renseignée.

## 5. Architecture technique

Architecture : monolithe modulaire Odoo. Chaque addon a une responsabilité précise ; les modules natifs sont étendus par héritage, jamais modifiés.

| Addon | Responsabilité | Priorité |
|---|---|---|
| `upt_core` | Équipements (héritage), catégories, garanties, configuration | P0 |
| `upt_helpdesk` | Tickets SAV et d'intervention (panne, réclamation, retour), étapes, priorités, SLA, notifications | P0 |
| `upt_field_service` | Interventions, techniciens, planning, bon d'intervention | P0 |
| `upt_stock` | Pièces, disponibilité, consommation, devis depuis intervention | P1 |
| `upt_contract` | Contrats et maintenance préventive | P1 |
| `upt_portal` | Espace client | P2 |
| `upt_reporting` | Vues d'analyse, rapports QWeb | P2 |
| `upt_api` | API REST sécurisée | Bonus |
| `upt_ai` | Services IA isolés | Bonus |

### 5.1 Dépendances indicatives (à vérifier)

- `upt_core` : `base`, `mail`, `maintenance`, `stock` si les produits sont référencés.
- `upt_helpdesk` : `upt_core`, `mail`, `resource`.
- `upt_field_service` : `upt_core`, `upt_helpdesk`, `hr` si nécessaire.
- `upt_stock` : `upt_field_service`, `stock`, `purchase`, `sale`.
- `upt_contract` : `upt_field_service`, `sale`, `account`.

Éviter les dépendances circulaires : valider le diagramme avant de générer les manifestes.

### 5.2 Conventions Odoo 18

- Vues liste en `<list>` (et non `<tree>`) ; `invisible`, `readonly` et `required` en expressions directes.
- ORM obligatoire ; tout SQL brut est justifié par écrit.
- Références métier générées par `ir.sequence`.
- Un fichier de test par règle métier critique ; données de démo séparées des données de configuration.

### 5.3 Structure du dépôt

```
uptime-service/
├── addons/ upt_core, upt_helpdesk, upt_field_service, ...
├── config/odoo.conf
├── scripts/ start.sh, backup.sh, import_data.py
├── data_samples/ equipements.csv, clients.csv, pieces.csv
├── docs/ cahier_des_charges, architecture, decisions,
│ recette, guide_parametrage, user_guide,
│ processus_as_is_to_be
├── docker-compose.yml, Dockerfile, requirements.txt
└── .env.example, .gitignore, README.md
```

## 6. Modèle de données

| Modèle | Rôle |
|---|---|
| `maintenance.equipment` (hérité) | Équipement client enrichi (garantie, état, site, compteur) |
| `maintenance.equipment.category` (natif) | Catégories |
| `upt.ticket` / `upt.ticket.stage` | Tickets et étapes configurables |
| `upt.sla.policy` / `upt.sla.line` | Politiques et règles SLA |
| `upt.intervention` / `upt.intervention.type` | Interventions et leurs types |
| `upt.intervention.line` | Pièces et prestations d'une intervention |
| `upt.contract` / `upt.contract.line` | Contrats et équipements couverts |
| `upt.maintenance.plan` / `upt.maintenance.schedule` | Plans et échéances préventives |

Relations : un client possède plusieurs équipements ; un équipement a plusieurs tickets ; un ticket génère une ou plusieurs interventions ; une intervention contient des lignes ; un contrat couvre plusieurs équipements et définit des échéances.

Contraintes : unicité des références, validation des périodes de dates, cohérence entre le client du ticket et celui de l'équipement, unicité (contrat, équipement, date d'échéance) pour les visites préventives.

## 7. Scénarios et critères d'acceptation

### 7.1 UC-01 – Déclaration d'une panne

1. Le responsable (ou le client via le portail plus tard) crée un ticket sur un équipement.
2. Le système vérifie la garantie et le contrat, détermine la priorité et l'échéance SLA.
3. Le responsable est notifié et affecte un technicien.

Résultat : ticket traçable, couverture identifiée, échéance calculée.

### 7.2 UC-02 – Dépannage

1. Le technicien ouvre son intervention, renseigne le diagnostic et ajoute les pièces.
2. Le système vérifie le stock ; les mouvements suivent les règles Odoo.
3. Le technicien saisit le temps passé ; le responsable valide ; le ticket passe à Resolved.

Résultat : intervention, pièces consommées et coût historisés.

### 7.3 UC-03 – Maintenance préventive

1. Un contrat est créé avec ses équipements et sa fréquence.
2. Une action planifiée génère une intervention par échéance éligible.
3. Le système vérifie qu'aucune intervention équivalente n'existe déjà.

Résultat : aucune génération en double, même si l'action s'exécute plusieurs fois.

### 7.4 UC-04 – Réclamation SAV sous garantie

1. Un client signale un défaut sur un équipement récemment installé ; le responsable crée un ticket de type « réclamation ».
2. Le système détecte que la garantie est valide et marque le ticket comme non facturable.
3. Une intervention de remplacement est planifiée ; la pièce défectueuse est retournée en stock avec un motif, et la pièce de remplacement est sortie du stock.
4. Le ticket est clôturé avec la cause du défaut renseignée.

Résultat : réclamation traitée sans facturation, retour de pièce tracé, historique complet sur la fiche de l'équipement.

### 7.5 Critères d'acceptation

| ID | Critère | Attendu |
|---|---|---|
| AC-01 | Référence équipement | Unique et automatique |
| AC-02 | Création de ticket | Référence unique, liens cohérents |
| AC-03 | Garantie | Statut calculé à partir des dates |
| AC-04 | Affectation | Seuls les techniciens autorisés |
| AC-05 | SLA | Échéance correcte selon le calendrier ouvré |
| AC-06 | Stock | Quantités cohérentes avec les mouvements |
| AC-07 | Facturation | Couverture et montant vérifiés |
| AC-08 | Sécurité | Aucun accès non autorisé |
| AC-09 | Préventif | Aucune génération en double |
| AC-10 | Reprise de données | Import CSV sans doublon, avec rapport d'erreurs |

## 8. Livrables d'implémentation (approche intégrateur)

Ces livrables démontrent la capacité à cadrer, paramétrer, migrer et faire valider, au-delà du développement.

| Livrable | Contenu |
|---|---|
| `docs/processus_as_is_to_be.md` | Une page : avant (e-mails, tableurs, carnets) et après (Uptime Service) |
| `docs/guide_parametrage.md` | Ce qui se configure dans l'interface (catégories, SLA, types, séquences) et ce qui est codé |
| `scripts/import_data.py` + `data_samples/` | Import CSV de clients, équipements et pièces avec contrôle des doublons et rapport d'erreurs |
| `docs/recette.md` | Scénarios de recette : étapes, résultat attendu, résultat obtenu, statut |
| `docs/user_guide.md` | Guide utilisateur par rôle (responsable, technicien, magasinier) |
| Vidéo de démonstration | 3 minutes : panne → ticket → intervention → pièces → facture |

Exemple de scénario de recette : « Un équipement sous garantie tombe en panne : le ticket est créé, la couverture « garantie » est détectée, l'intervention est générée sans facturation, la pièce est sortie du stock. »

## 9. Reporting (vues natives d'abord)

Rapports PDF (QWeb) : bon d'intervention (priorité), fiche équipement, historique de maintenance, rapport mensuel.

| Indicateur | Définition |
|---|---|
| Tickets ouverts | Tickets non clôturés |
| Tickets en retard | Échéance dépassée |
| Respect SLA | Tickets respectant l'objectif / tickets évaluables |
| Temps moyen de résolution | Durée moyenne ouverture → résolution |
| Pannes récurrentes | Équipements ou catégories avec le plus de tickets |
| Coût moyen d'intervention | Pièces et prestations |
| Charge technicien | Interventions et temps par technicien |
| Visites préventives à venir | Échéances de la période |

## 10. Phase 2 – API et IA (après stabilisation)

API REST : quelques endpoints (équipements, tickets, interventions) ; évaluer les clés API natives d'Odoo avant d'écrire un mécanisme JWT.

IA : module isolé `upt_ai` (classification et priorisation de tickets, résumé de l'historique d'un équipement, aide au diagnostic). Architecture : Odoo → service IA → API LLM → résultat structuré → validation humaine. Aucune décision technique ou financière exécutée automatiquement. Ne mentionner l'IA dans le CV qu'une fois une fonction réellement implémentée.

## 11. Exigences non fonctionnelles

- Tests écrits au fil du développement pour : SLA, garantie, unicité des références, antidoublon préventif, isolation par rôle.
- Sécurité : ACL et Record Rules sur chaque modèle, revue avant la v1.0.
- Performance : champs calculés stockés si utile, index sur les champs de recherche fréquents.
- Traçabilité : chatter sur équipements, tickets et interventions.
- Reproductibilité : installation complète par Docker Compose avec données de démonstration.

## 12. Planning réaliste sur 5 semaines

Le PFE commençant en janvier, l'essentiel est livré avant le 1er janvier.

| Sem. | Dates | Travaux | Livrable / version |
|---|---|---|---|
| S1 | 28 nov – 4 déc | Dépôt, Docker, vérification des modules natifs, architecture, secteur et données de démo, `upt_core` | v0.1.0 : équipements, garanties, sécurité |
| S2 | 5 – 11 déc | `upt_helpdesk` : tickets SAV et pannes, workflow, priorités, SLA avec calendrier ouvré, notifications ; tests SLA | v0.2.0 : tickets et SLA |
| S3 | 12 – 18 déc | `upt_field_service` : interventions, planning, vue calendrier, bon d'intervention PDF | v0.3.0 : cycle d'intervention complet |
| S4 | 19 – 25 déc | `upt_stock` (pièces, devis, facture) et `upt_contract` (contrats, préventif anti-doublons) | v0.4.0 : stock, facturation, contrats |
| S5 | 26 déc – 1er jan | Reprise de données, recette, guide de paramétrage, AS-IS/TO-BE, audit sécurité, README, vidéo | v1.0.0-beta démontrable |

MVP à démontrer vers le 12 décembre : créer un équipement avec sa garantie, créer un ticket, affecter un technicien, créer une intervention avec diagnostic, clôturer l'intervention et le ticket avec un historique complet.

Règle de coupure : si le retard dépasse une semaine, on coupe le contrat avancé, puis le reporting, puis le portail, l'API et l'IA. Jamais le parcours équipement → ticket → intervention → résolution.

Après le 1er janvier (en parallèle du PFE, au rythme possible) : portail client minimal, rapports avancés, API REST, dashboard OWL, IA.

## 13. Risques et mesures

| Risque | Mesure |
|---|---|
| Planning serré avec le PFE | Version utile dès fin décembre ; extensions après |
| Chevauchement avec le natif (`maintenance`) | Analyse dès S1 ; choix justifiés dans `decisions.md` |
| Dépendance à un module absent | Vérifier chaque module avant de l'ajouter à `depends` |
| Code généré non compris | Relecture de chaque diff, tests rédigés par toi sur les règles critiques |
| Doublons de visites préventives | Contrainte d'unicité et test dédié |
| Fuite de données | Record Rules, tests d'isolation, `sudo()` justifié |
| Perte de temps sur Docker | Compose figé dès S1, sauvegardes régulières |

## 14. Environnement et commandes

| Composant | Choix |
|---|---|
| ERP | Odoo 18 Community |
| Base de données | PostgreSQL (version compatible avec l'image Odoo retenue) |
| Conteneurs | Docker Compose |
| IDE | VS Code |
| Versionnement | Git / GitHub |

```
git init && git branch -M main && git checkout -b develop
docker compose up -d
docker compose exec odoo odoo -d upt_dev -i upt_core --stop-after-init
docker compose exec odoo odoo -d upt_dev -u upt_core --stop-after-init
```

Adapter les noms de service et de base à ton `docker-compose.yml`, et sauvegarder avant toute opération sensible.

## 15. GitHub, livrables et CV

Dépôt : `uptime-service`. Description : « Odoo 18 Community app for HVAC and industrial equipment maintenance and after-sales service: tickets, interventions, spare parts, contracts and warranties. »

Livrables finaux : README avec captures, cahier des charges, architecture, schéma de données, installation Docker, documentation de chaque addon, recette, guide utilisateur, vidéo.

Versions : v0.1.0 core · v0.2.0 tickets et SLA · v0.3.0 interventions · v0.4.0 stock, facturation, contrats · v1.0.0-beta recette et reprise de données · v1.0.0 stable.

Formulation CV (à n'ajouter qu'avec des commits réels) :

> Uptime Service – Maintenance HVAC et industrielle sur Odoo 18 Community | 2026 – En cours
>
> Odoo 18 Community, Python, PostgreSQL, XML, QWeb, Docker
>
> Conception et développement de modules Odoo (équipements, tickets SLA, interventions, contrats, stock) avec sécurité par groupes et règles d'accès. Mise en œuvre type intégrateur : paramétrage, reprise de données CSV, plan de recette et guide utilisateur.

## 16. Plan d'action des trois premiers jours

| Jour | Tâches |
|---|---|
| Jour 1 | Créer le dépôt `uptime-service`, installer Docker, démarrer Odoo 18 Community et PostgreSQL, créer `upt_dev`, lister les modules disponibles |
| Jour 2 | Générer `docs/architecture.md` et `docs/decisions.md`, comparer `maintenance.equipment` et `maintenance.request`, valider les dépendances, définir le jeu de données de démo HVAC |
| Jour 3 | Squelette de `upt_core` : extension de l'équipement, séquence, vues, ACL, Record Rules, installation, test, premier commit |

## 17. Références

- Documentation développeur Odoo 18 : odoo.com/documentation/18.0/developer.html (ORM, sécurité, tests).
- Code source : github.com/odoo/odoo, branche 18.0.
- Modules OCA (helpdesk, maintenance, fieldservice) : github.com/OCA.

**Conclusion.** L'objectif est un parcours complet et démontrable avant la fin décembre : équipement → ticket → technicien → intervention → pièces → facture, complété par les livrables d'un vrai projet d'intégration (recette, reprise de données, paramétrage).
