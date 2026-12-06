#!/usr/bin/env python3
"""Import CSV idempotent des clients, pièces et équipements vers Odoo 18 via XML-RPC.

Utilise uniquement la bibliothèque standard Python (csv, xmlrpc.client, argparse, os).
Les identifiants sont lus depuis l'environnement ou le fichier .env (jamais en dur).
"""

import argparse
import csv
import os
import sys
import xmlrpc.client
from datetime import datetime
from pathlib import Path


def load_dotenv(env_path: Path) -> None:
    """Charge les variables d'un fichier .env sans écraser l'environnement existant."""
    if not env_path.is_file():
        return
    with env_path.open("r", encoding="utf-8") as fh:
        for raw_line in fh:
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            key = key.strip()
            value = value.strip().strip('"').strip("'")
            if key:
                os.environ.setdefault(key, value)


def normalize_text(value: str) -> str:
    """Normalise une chaîne (trim + espaces multiples + minuscules) pour détecter les doublons."""
    return " ".join((value or "").strip().lower().split())


def parse_iso_date(value: str, field_name: str):
    """Valide une date au format YYYY-MM-DD (ou retourne None si vide)."""
    raw = (value or "").strip()
    if not raw:
        return None
    try:
        return datetime.strptime(raw, "%Y-%m-%d").date()
    except ValueError as exc:
        raise ValueError(f"Date invalide pour {field_name} : '{raw}' (attendu YYYY-MM-DD)") from exc


class OdooXmlRpcClient:
    """Client léger XML-RPC Odoo (bibliothèque standard uniquement)."""

    def __init__(self, url: str, db: str, user: str, password: str):
        self.url = url.rstrip("/")
        self.db = db
        self.user = user
        self.password = password
        common = xmlrpc.client.ServerProxy(f"{self.url}/xmlrpc/2/common")
        self.uid = common.authenticate(self.db, self.user, self.password, {})
        if not self.uid:
            raise RuntimeError(
                f"Échec d'authentification XML-RPC sur {self.url} (base={self.db}, user={self.user})."
            )
        self.models = xmlrpc.client.ServerProxy(f"{self.url}/xmlrpc/2/object")

    def execute(self, model: str, method: str, *args, **kwargs):
        return self.models.execute_kw(self.db, self.uid, self.password, model, method, list(args), kwargs)


def import_clients(rpc: OdooXmlRpcClient, csv_path: Path, dry_run: bool, errors: list):
    stats = {"created": 0, "duplicates": 0, "errors": 0}
    existing = rpc.execute("res.partner", "search_read", [], fields=["id", "name", "parent_id"])
    by_norm_name = {
        normalize_text(p["name"]): {"id": p["id"], "parent_id": p.get("parent_id")}
        for p in existing
        if p.get("name")
    }

    with csv_path.open("r", encoding="utf-8-sig", newline="") as fh:
        reader = csv.DictReader(fh)
        for line_no, row in enumerate(reader, start=2):
            try:
                name = (row.get("name") or "").strip()
                if not name:
                    raise ValueError("Nom du client/site obligatoire manquant.")
                norm_name = normalize_text(name)
                if norm_name in by_norm_name:
                    stats["duplicates"] += 1
                    continue

                parent_name = (row.get("parent_name") or "").strip()
                parent_id = False
                if parent_name:
                    parent_norm = normalize_text(parent_name)
                    if parent_norm not in by_norm_name:
                        raise ValueError(f"Client parent introuvable : '{parent_name}'.")
                    parent_id = by_norm_name[parent_norm]["id"]

                is_company = (row.get("is_company") or "1").strip().lower() in ("1", "true", "oui")
                vals = {
                    "name": name,
                    "is_company": False if parent_id else is_company,
                    "street": (row.get("street") or "").strip() or False,
                    "city": (row.get("city") or "").strip() or False,
                    "phone": (row.get("phone") or "").strip() or False,
                    "email": (row.get("email") or "").strip() or False,
                }
                if parent_id:
                    vals["parent_id"] = parent_id
                    vals["type"] = "delivery"

                if dry_run:
                    by_norm_name[norm_name] = {"id": -line_no, "parent_id": [parent_id, parent_name] if parent_id else False}
                else:
                    rec_id = rpc.execute("res.partner", "create", vals)
                    by_norm_name[norm_name] = {"id": rec_id, "parent_id": [parent_id, parent_name] if parent_id else False}
                stats["created"] += 1
            except Exception as exc:
                stats["errors"] += 1
                errors.append({"ligne": line_no, "fichier": csv_path.name, "erreur": str(exc)})
    return stats, by_norm_name


def import_pieces(rpc: OdooXmlRpcClient, csv_path: Path, dry_run: bool, errors: list) -> dict:
    stats = {"created": 0, "duplicates": 0, "errors": 0}
    existing = rpc.execute(
        "product.product",
        "search_read",
        [("default_code", "!=", False)],
        fields=["id", "default_code"],
    )
    by_code = {p["default_code"].strip().lower(): p["id"] for p in existing if p.get("default_code")}

    with csv_path.open("r", encoding="utf-8-sig", newline="") as fh:
        reader = csv.DictReader(fh)
        for line_no, row in enumerate(reader, start=2):
            try:
                code = (row.get("default_code") or "").strip()
                name = (row.get("name") or "").strip()
                if not code:
                    raise ValueError("Référence interne (default_code) obligatoire manquante.")
                if not name:
                    raise ValueError("Désignation du produit (name) obligatoire manquante.")
                code_key = code.lower()
                if code_key in by_code:
                    stats["duplicates"] += 1
                    continue

                list_price = float((row.get("list_price") or "0").strip())
                standard_price = float((row.get("standard_price") or "0").strip())
                if list_price < 0 or standard_price < 0:
                    raise ValueError("Les prix ne peuvent pas être négatifs.")

                is_storable = (row.get("is_storable") or "1").strip().lower() in ("1", "true", "oui")
                vals = {
                    "default_code": code,
                    "name": name,
                    "type": (row.get("type") or "consu").strip() or "consu",
                    "is_storable": is_storable,
                    "list_price": list_price,
                    "standard_price": standard_price,
                }
                if dry_run:
                    by_code[code_key] = -line_no
                else:
                    rec_id = rpc.execute("product.product", "create", vals)
                    by_code[code_key] = rec_id
                stats["created"] += 1
            except Exception as exc:
                stats["errors"] += 1
                errors.append({"ligne": line_no, "fichier": csv_path.name, "erreur": str(exc)})
    return stats


def import_equipements(
    rpc: OdooXmlRpcClient, csv_path: Path, dry_run: bool, errors: list, dry_partners: dict = None
) -> dict:
    stats = {"created": 0, "duplicates": 0, "errors": 0}
    existing_eq = rpc.execute(
        "maintenance.equipment",
        "search_read",
        [("serial_no", "!=", False)],
        fields=["id", "serial_no"],
    )
    by_serial = {e["serial_no"].strip().lower(): e["id"] for e in existing_eq if e.get("serial_no")}

    if dry_run and dry_partners is not None:
        partner_by_norm = dry_partners
    else:
        partners = rpc.execute("res.partner", "search_read", [], fields=["id", "name", "parent_id"])
        partner_by_norm = {normalize_text(p["name"]): p for p in partners if p.get("name")}

    categories = rpc.execute("maintenance.equipment.category", "search_read", [], fields=["id", "name"])
    cat_by_norm = {normalize_text(c["name"]): c["id"] for c in categories if c.get("name")}

    with csv_path.open("r", encoding="utf-8-sig", newline="") as fh:
        reader = csv.DictReader(fh)
        for line_no, row in enumerate(reader, start=2):
            try:
                name = (row.get("name") or "").strip()
                serial_no = (row.get("serial_no") or "").strip()
                if not name:
                    raise ValueError("Nom de l'équipement obligatoire manquant.")
                if not serial_no:
                    raise ValueError("Numéro de série obligatoire pour l'import anti-doublon.")
                serial_key = serial_no.lower()
                if serial_key in by_serial:
                    stats["duplicates"] += 1
                    continue

                client_name = (row.get("client_name") or "").strip()
                if not client_name or normalize_text(client_name) not in partner_by_norm:
                    raise ValueError(f"Client introuvable : '{client_name}'.")
                client_rec = partner_by_norm[normalize_text(client_name)]

                site_name = (row.get("site_name") or "").strip()
                site_id = False
                if site_name:
                    site_rec = partner_by_norm.get(normalize_text(site_name))
                    if not site_rec:
                        raise ValueError(f"Site introuvable : '{site_name}'.")
                    parent_ref = site_rec["parent_id"][0] if site_rec.get("parent_id") else False
                    if site_rec["id"] != client_rec["id"] and parent_ref != client_rec["id"]:
                        raise ValueError(f"Le site '{site_name}' n'appartient pas au client '{client_name}'.")
                    site_id = site_rec["id"]

                cat_name = (row.get("category_name") or "").strip()
                category_id = False
                if cat_name:
                    category_id = cat_by_norm.get(normalize_text(cat_name))
                    if not category_id:
                        raise ValueError(f"Catégorie introuvable : '{cat_name}'.")

                w_start = parse_iso_date(row.get("warranty_start_date") or "", "warranty_start_date")
                w_end = parse_iso_date(row.get("warranty_date") or "", "warranty_date")
                if w_start and w_end and w_start > w_end:
                    raise ValueError("Date début garantie postérieure à la date de fin.")

                vals = {
                    "name": name,
                    "serial_no": serial_no,
                    "client_id": client_rec["id"],
                    "site_id": site_id,
                    "category_id": category_id,
                    "brand": (row.get("brand") or "").strip() or False,
                    "model": (row.get("model") or "").strip() or False,
                    "warranty_start_date": w_start.isoformat() if w_start else False,
                    "warranty_date": w_end.isoformat() if w_end else False,
                    "state": (row.get("state") or "active").strip() or "active",
                }
                if dry_run:
                    by_serial[serial_key] = -line_no
                else:
                    rec_id = rpc.execute("maintenance.equipment", "create", vals)
                    by_serial[serial_key] = rec_id
                stats["created"] += 1
            except Exception as exc:
                stats["errors"] += 1
                errors.append({"ligne": line_no, "fichier": csv_path.name, "erreur": str(exc)})
    return stats


def write_error_report(report_path: Path, errors: list) -> None:
    with report_path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=["ligne", "fichier", "erreur"])
        writer.writeheader()
        writer.writerows(errors)


def main() -> int:
    repo_root = Path(__file__).resolve().parent.parent
    load_dotenv(repo_root / ".env")

    parser = argparse.ArgumentParser(description="Reprise CSV Uptime Service vers Odoo 18 (XML-RPC).")
    parser.add_argument("--data-dir", default=str(repo_root / "data_samples"), help="Dossier contenant les CSV.")
    parser.add_argument("--report", default=str(repo_root / "import_report.csv"), help="Fichier rapport d'erreurs.")
    parser.add_argument("--db", default=os.environ.get("ODOO_DB") or os.environ.get("ODOO_DB_NAME", "upt_dev"))
    parser.add_argument("--url", default=os.environ.get("ODOO_URL", "http://localhost:8069"))
    parser.add_argument("--user", default=os.environ.get("ODOO_USER", "admin"))
    parser.add_argument("--password", default=os.environ.get("ODOO_PASSWORD") or os.environ.get("ODOO_ADMIN_PASSWD", ""))
    parser.add_argument("--dry-run", action="store_true", help="Valide sans créer d'enregistrement dans Odoo.")
    args = parser.parse_args()

    if not args.password:
        print("Erreur : mot de passe manquant (ODOO_PASSWORD ou ODOO_ADMIN_PASSWD).", file=sys.stderr)
        return 2

    rpc = OdooXmlRpcClient(args.url, args.db, args.user, args.password)
    data_dir = Path(args.data_dir)
    errors = []

    res_clients, dry_partners = import_clients(rpc, data_dir / "clients.csv", args.dry_run, errors)
    res_pieces = import_pieces(rpc, data_dir / "pieces.csv", args.dry_run, errors)
    res_eqp = import_equipements(rpc, data_dir / "equipements.csv", args.dry_run, errors, dry_partners)

    report_path = Path(args.report)
    write_error_report(report_path, errors)

    total_created = res_clients["created"] + res_pieces["created"] + res_eqp["created"]
    total_dup = res_clients["duplicates"] + res_pieces["duplicates"] + res_eqp["duplicates"]
    total_err = res_clients["errors"] + res_pieces["errors"] + res_eqp["errors"]
    mode = "DRY-RUN" if args.dry_run else "IMPORT"
    print(f"[{mode}] clients={res_clients} | pieces={res_pieces} | equipements={res_eqp}")
    print(f"[{mode}] TOTAL créés={total_created}, doublons ignorés={total_dup}, erreurs={total_err} (rapport: {report_path})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
