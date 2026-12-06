# Guide Utilisateur par Rôle — Uptime Service

---

## 1. Responsable Maintenance & SAV (`group_upt_manager`)

1. Ouvrir `Uptime Service → Équipements` et créer ou vérifier la fiche équipement (client propriétaire, site enfant, n° de série, dates de garantie).
2. Depuis `Tickets & SAV → Nouveau`, créer un ticket sur l'équipement : la couverture (`Contrat`, `Garantie` ou `Facturable`) et les deux échéances SLA sont calculées automatiquement.
3. Cliquer sur **Qualifier**, sélectionner un technicien habilité (`group_upt_technician`), puis cliquer sur **Affecter** (enregistre la date de prise en charge).
4. Depuis le ticket ou `Interventions`, créer une intervention, affecter le technicien et suivre son avancement dans la vue **Calendrier**.
5. Surveiller les filtres **À risque** et **En retard** ainsi que les activités planifiées automatiquement par le cron SLA.
6. À la fin des travaux (`Terminée`), vérifier le diagnostic, les travaux réalisés et les pièces, puis cliquer sur **Valider** (déclenche les mouvements de stock) et imprimer le **Bon d'intervention** PDF.
7. Revenir sur le ticket, saisir la résolution (et la décision SAV si réclamation), puis cliquer sur **Clôturer** avec la note de satisfaction (1 à 5).

---

## 2. Technicien (`group_upt_technician`)

1. Ouvrir `Uptime Service → Tickets & SAV` : seuls les tickets qui vous sont affectés apparaissent.
2. Ouvrir le ticket affecté et cliquer sur **Démarrer** pour passer en `En cours` (ou **Attente client** / **Attente pièces** si bloqué).
3. Ouvrir l'intervention assignée depuis `Interventions` (liste ou vue Calendrier) et cliquer sur **Démarrer**.
4. Saisir le **Diagnostic** et les **Travaux réalisés** dans l'onglet *Compte rendu technique*.
5. Dans l'onglet *Prestations & Pièces*, ajouter la main-d'œuvre, les pièces consommées (vérifier la colonne `Quantité libre`) ou les retours de pièces défectueuses avec motif obligatoire.
6. Mettre à jour le **Compteur d'heures** sur la fiche équipement si nécessaire.
7. Cliquer sur **Terminer** sur l'intervention puis sur **Résoudre** sur le ticket une fois l'intervention validée par le responsable.

---

## 3. Magasinier (`group_upt_stock_user`)

1. Ouvrir `Inventaire → Produits → Produits` pour consulter les pièces de rechange et leurs quantités disponibles (`free_qty`).
2. Vérifier les seuils configurés dans `Inventaire → Opérations → Réapprovisionnement` (min/max).
3. Consulter `Uptime Service → Interventions` en lecture seule pour anticiper les pièces demandées sur les interventions en cours.
4. Suivre les transferts générés automatiquement vers l'emplacement virtuel `Consommation interventions` lors de la validation manager.
5. Contrôler les transferts de retour créés pour les pièces défectueuses réintégrées avec motif SAV.
6. Traiter les commandes fournisseurs ou réceptions d'achat déclenchées sous le seuil minimal.

---

## 4. Commercial (`group_upt_sales_user`)

1. Ouvrir `Uptime Service → Contrats → Nouveau`, sélectionner le client, la période, la fréquence, le type de couverture et le quota d'interventions incluses.
2. Ajouter les équipements couverts dans l'onglet *Équipements couverts* et cliquer sur **Activer**.
3. Créer un **Plan préventif** lié au contrat et cliquer sur **Générer les échéances** (les interventions préventives seront créées automatiquement par le cron quotidien).
4. Suivre la consommation du quota (`Interventions décomptées` / `Quota restant`) directement sur la fiche contrat.
5. Ouvrir `Uptime Service → Interventions` sur une intervention `Validée` dont le ticket est `Facturable`.
6. Cliquer sur **Créer un devis** pour générer un devis brouillon (`sale.order` avec TVA 20 %) regroupant prestations et pièces, puis le vérifier et le confirmer dans Ventes.
