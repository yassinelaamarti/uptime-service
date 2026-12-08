from datetime import date, timedelta
import re

from psycopg2 import IntegrityError

from odoo.exceptions import AccessError, ValidationError
from odoo.tests.common import TransactionCase, tagged
from odoo.tools import mute_logger


@tagged('post_install', '-at_install')
class TestUptEquipment(TransactionCase):
    """Tests unitaires de upt_core sur maintenance.equipment."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Equipment = cls.env['maintenance.equipment']
        cls.Partner = cls.env['res.partner']
        cls.Category = cls.env['maintenance.equipment.category']
        cls.Users = cls.env['res.users']

        cls.category_hvac = cls.env.ref('upt_core.upt_category_climatisation')
        cls.client = cls.Partner.create({
            'name': 'Client Test Maroc',
            'is_company': True,
        })
        cls.site = cls.Partner.create({
            'name': 'Site Test Casablanca',
            'parent_id': cls.client.id,
            'type': 'delivery',
        })

        # Utilisateurs de test pour chaque groupe
        cls.user_tech = cls._create_test_user('upt_tech', 'upt_core.group_upt_technician')
        cls.user_stock = cls._create_test_user('upt_stock', 'upt_core.group_upt_stock_user')
        cls.user_sales = cls._create_test_user('upt_sales', 'upt_core.group_upt_sales_user')
        cls.user_manager = cls._create_test_user('upt_mgr', 'upt_core.group_upt_manager')
        cls.user_admin = cls._create_test_user('upt_adm', 'upt_core.group_upt_admin')

    @classmethod
    def _create_test_user(cls, login, group_xmlid):
        group = cls.env.ref(group_xmlid)
        return cls.Users.create({
            'name': f'Test {login}',
            'login': login,
            'email': f'{login}@uptime.test',
            'groups_id': [(6, 0, [group.id])],
        })

    # ------------------------------------------------------------------
    # 1. Séquence et unicité de référence / numéro de série
    # ------------------------------------------------------------------
    def test_01_code_sequence_and_uniqueness(self):
        eq1 = self.Equipment.create({'name': 'Split Daikin 1', 'client_id': self.client.id})
        eq2 = self.Equipment.create({'name': 'Split Daikin 2', 'client_id': self.client.id})

        self.assertTrue(eq1.code.startswith('EQP/'))
        self.assertTrue(eq2.code.startswith('EQP/'))
        self.assertNotEqual(eq1.code, eq2.code)

    def test_02_serial_no_normalization_and_uniqueness(self):
        eq1 = self.Equipment.create({'name': 'Sans série 1', 'serial_no': '   '})
        eq2 = self.Equipment.create({'name': 'Sans série 2', 'serial_no': ''})
        self.assertFalse(eq1.serial_no)
        self.assertFalse(eq2.serial_no)

        eq3 = self.Equipment.create({'name': 'Avec série A', 'serial_no': 'SN-TEST-001'})
        with self.assertRaises(IntegrityError), mute_logger('odoo.sql_db'):
            with self.env.cr.savepoint():
                self.Equipment.create({'name': 'Avec série B', 'serial_no': 'SN-TEST-001'})

        # Normalisation également lors du write()
        eq3.write({'serial_no': '   '})
        self.assertFalse(eq3.serial_no)

    # ------------------------------------------------------------------
    # 2. Garantie : statut stocké, vérification à date, cron idempotent
    # ------------------------------------------------------------------
    def test_03_warranty_status_and_reference_date(self):
        today = date(2026, 11, 24)
        eq_none = self.Equipment.create({'name': 'Sans garantie'})
        self.assertEqual(eq_none.warranty_status, 'none')
        self.assertFalse(eq_none.is_warranty_valid_at(today))

        eq_valid = self.Equipment.create({
            'name': 'Garantie active',
            'warranty_start_date': date(2026, 1, 1),
            'warranty_date': date(2026, 12, 31),
        })
        self.assertTrue(eq_valid.is_warranty_valid_at(date(2026, 6, 15)))
        self.assertFalse(eq_valid.is_warranty_valid_at(date(2025, 12, 31)))
        self.assertFalse(eq_valid.is_warranty_valid_at(date(2027, 1, 1)))

    def test_04_warranty_cron_refresh_and_idempotency(self):
        ref_date = date(2026, 11, 24)
        eq_expiring = self.Equipment.create({
            'name': 'Groupe Froid Alerte',
            'category_id': self.category_hvac.id,
            'warranty_start_date': date(2025, 1, 1),
            'warranty_date': ref_date + timedelta(days=10),
            'state': 'active',
            'technician_user_id': self.user_tech.id,
        })
        eq_already_expired = self.Equipment.create({
            'name': 'Pompe Expirée',
            'warranty_start_date': date(2024, 1, 1),
            'warranty_date': ref_date - timedelta(days=5),
            'state': 'active',
        })

        # Premier passage du cron
        self.Equipment._cron_check_warranty_expiration(days_before=30, reference_date=ref_date)
        self.assertEqual(eq_expiring.warranty_status, 'valid')
        self.assertEqual(eq_already_expired.warranty_status, 'expired')
        self.assertTrue(eq_expiring.warranty_alert_sent)
        self.assertEqual(len(eq_expiring.activity_ids), 1)

        # Deuxième passage : aucune activité en double
        self.Equipment._cron_check_warranty_expiration(days_before=30, reference_date=ref_date)
        self.assertEqual(len(eq_expiring.activity_ids), 1)

        # Passage ultérieur après expiration : statut passe à 'expired'
        later_date = ref_date + timedelta(days=20)
        self.Equipment._cron_check_warranty_expiration(days_before=30, reference_date=later_date)
        self.assertEqual(eq_expiring.warranty_status, 'expired')

    # ------------------------------------------------------------------
    # 3. Validation des dates et compteur d'heures
    # ------------------------------------------------------------------
    def test_05_date_and_hours_constraints(self):
        with self.assertRaises(ValidationError):
            self.Equipment.create({
                'name': 'Garantie invalide',
                'warranty_start_date': date(2026, 10, 1),
                'warranty_date': date(2026, 9, 1),
            })

        with self.assertRaises(ValidationError):
            self.Equipment.create({
                'name': 'Dates cycle invalides',
                'purchase_date': date(2026, 5, 10),
                'installation_date': date(2026, 5, 1),
            })

        with self.assertRaises(ValidationError):
            self.Equipment.create({
                'name': 'Compteur négatif',
                'operating_hours': -10.0,
            })

    # ------------------------------------------------------------------
    # 4. Sécurité : droits d'accès par groupe
    # ------------------------------------------------------------------
    def test_06_access_rights_by_group(self):
        eq = self.Equipment.create({
            'name': 'Équipement Sécurité',
            'client_id': self.client.id,
            'site_id': self.site.id,
            'state': 'draft',
        })

        # Technicien : lecture + écriture OK, création/suppression interdites
        eq_tech = eq.with_user(self.user_tech)
        self.assertEqual(eq_tech.name, 'Équipement Sécurité')
        eq_tech.write({'operating_hours': 125.0, 'state': 'active'})
        self.assertEqual(eq.operating_hours, 125.0)
        with self.assertRaises(AccessError):
            self.Equipment.with_user(self.user_tech).create({'name': 'Interdit Tech'})
        with self.assertRaises(AccessError):
            eq_tech.unlink()

        # Magasinier & Commercial : lecture seule
        for ro_user in (self.user_stock, self.user_sales):
            eq_ro = eq.with_user(ro_user)
            self.assertEqual(eq_ro.name, 'Équipement Sécurité')
            with self.assertRaises(AccessError):
                eq_ro.write({'operating_hours': 200.0})
            with self.assertRaises(AccessError):
                self.Equipment.with_user(ro_user).create({'name': 'Interdit RO'})

        # Manager (implique maintenance.group_equipment_manager) : CRUD complet sur équipement
        eq_mgr = self.Equipment.with_user(self.user_manager).create({'name': 'Créé Manager'})
        eq_mgr.write({'brand': 'Carrier'})
        eq_mgr.unlink()
        self.assertFalse(eq_mgr.exists())

        # Admin : CRUD complet + cumul des droits
        eq_adm = self.Equipment.with_user(self.user_admin).create({'name': 'Créé Admin'})
        eq_adm.unlink()
        self.assertFalse(eq_adm.exists())

    # ------------------------------------------------------------------
    # 5. Cohérence client / site d'installation
    # ------------------------------------------------------------------
    def test_07_site_client_coherence(self):
        other_client = self.Partner.create({'name': 'Autre Client SA', 'is_company': True})
        other_site = self.Partner.create({
            'name': 'Site Autre Client',
            'parent_id': other_client.id,
            'type': 'delivery',
        })

        # Cas valides : site enfant du client OU client lui-même comme site
        eq_child = self.Equipment.create({
            'name': 'Équipement Site Enfant',
            'client_id': self.client.id,
            'site_id': self.site.id,
        })
        self.assertEqual(eq_child.site_id, self.site)

        eq_self_site = self.Equipment.create({
            'name': 'Équipement Client = Site',
            'client_id': self.client.id,
            'site_id': self.client.id,
        })
        self.assertEqual(eq_self_site.site_id, self.client)

        # Cas invalide 1 : site appartenant à un autre client
        with self.assertRaises(ValidationError):
            self.Equipment.create({
                'name': 'Site Mauvais Client',
                'client_id': self.client.id,
                'site_id': other_site.id,
            })

        # Cas invalide 2 : site renseigné sans client
        with self.assertRaises(ValidationError):
            self.Equipment.create({
                'name': 'Site Sans Client',
                'site_id': self.site.id,
            })

        # Cas invalide 3 : changement de client en laissant l'ancien site
        with self.assertRaises(ValidationError):
            eq_child.write({'client_id': other_client.id})

    # ------------------------------------------------------------------
    # 6. Groupes Uptime visibles dans le formulaire utilisateur (sans debug)
    # ------------------------------------------------------------------
    def test_08_uptime_groups_visible_in_user_form(self):
        self.env['res.groups']._update_user_groups_view()
        users_form_id = self.env.ref('base.view_users_form').id
        user_view_arch = self.env['res.users'].get_view(view_id=users_form_id, view_type='form')['arch']
        self.assertIn('Uptime Service', user_view_arch)
        sel_matches = re.findall(r'name="(sel_groups_[\d_]+)"', user_view_arch)
        visible_group_ids = set()
        for field_name in sel_matches:
            visible_group_ids.update(int(x) for x in field_name.replace('sel_groups_', '').split('_'))
        for xmlid in (
            'upt_core.group_upt_technician',
            'upt_core.group_upt_stock_user',
            'upt_core.group_upt_sales_user',
            'upt_core.group_upt_manager',
            'upt_core.group_upt_admin',
        ):
            grp = self.env.ref(xmlid)
            self.assertIn(grp.id, visible_group_ids, f"Groupe {xmlid} non exposé en sélection visible.")
