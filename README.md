# Uptime Service

Plateforme de gestion de la maintenance et du SAV d'équipements HVAC et industriels sur **Odoo 18 Community**.

## Stack technique
- Odoo 18.0 Community (Docker)
- PostgreSQL 16 (Alpine)
- Docker Compose

## Démarrage rapide

1. Copier `.env.example` vers `.env` et adapter les mots de passe :
   ```bash
   cp .env.example .env
   ```
2. Démarrer les conteneurs :
   ```bash
   docker compose up -d
   ```
3. Accéder à Odoo sur `http://localhost:8069`.

## Structure du dépôt
- `addons/` : modules Odoo personnalisés (`upt_*`)
- `config/` : configuration Odoo (`odoo.conf`)
- `scripts/` : scripts utilitaires (démarrage, sauvegarde, import)
- `data_samples/` : échantillons CSV pour la reprise de données
- `docs/` : documentation technique et fonctionnelle
