from datetime import datetime, timedelta

from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests.common import TransactionCase, tagged


@tagged('post_install', '-at_install')
class TestUptFieldService(TransactionCase):
    """Tests des règles critiques de upt_field_service."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Intervention = cls.env['upt.intervention']
        cls.Ticket = cls.env['upt.ticket']
        cls.Equipment = cls.env['maintenance.equipment']
        cls.Partner = cls.env['res.partner']
        cls.Users = cls.env['res.users']

        cls.type_repair = cls.env.ref('upt_field_service.intervention_type_repair')
        cls.ticket_type_breakdown = cls.env.ref('upt_helpdesk.ticket_type_breakdown')

        cls.client_a = cls.Partner.create({'name': 'Client FS A', 'is_company': True})
        cls.client_b = cls.Partner.create({'name': 'Client FS B', 'is_company': True})
        cls.eq_a = cls.Equipment.create({
            'name': 'Groupe Froid FS',
            'client_id': cls.client_a.id,
            'serial_no': 'FS-SN-001',
            'state': 'active',
        })
        cls.eq_b = cls.Equipment.create({
            'name': 'Pompe FS B',
            'client_id': cls.client_b.id,
            'state': 'active',
        })

        cls.user_tech_1 = cls._create_user('fs_tech1', 'upt_core.group_upt_technician')
        cls.user_tech_2 = cls._create_user('fs_tech2', 'upt_core.group_upt_technician')
        cls.user_stock = cls._create_user('fs_stock', 'upt_core.group_upt_stock_user')
        cls.user_manager = cls._create_user('fs_mgr', 'upt_core.group_upt_manager')
        cls.user_plain = cls._create_user('fs_plain', 'base.group_user')

        cls.ticket_a = cls.Ticket.create({
            'subject': 'Panne Groupe Froid FS',
            'client_id': cls.client_a.id,
            'equipment_id': cls.eq_a.id,
            'ticket_type_id': cls.ticket_type_breakdown.id,
            'technician_id': cls.user_tech_1.id,
        })
        cls.ticket_a.action_qualify()
        cls.ticket_a.action_assign()
        cls.ticket_a.action_start()

    @classmethod
    def _create_user(cls, login, group_xmlid):
        group = cls.env.ref(group_xmlid)
        return cls.Users.create({
            'name': f'Test {login}',
            'login': login,
            'email': f'{login}@uptime.test',
            'groups_id': [(6, 0, [group.id])],
        })

    def test_01_sequence_and_date_constraints(self):
        i1 = self.Intervention.create({
            'ticket_id': self.ticket_a.id,
            'client_id': self.client_a.id,
            'equipment_id': self.eq_a.id,
            'intervention_type_id': self.type_repair.id,
        })
        i2 = self.Intervention.create({
            'ticket_id': self.ticket_a.id,
            'client_id': self.client_a.id,
            'equipment_id': self.eq_a.id,
            'intervention_type_id': self.type_repair.id,
        })
        self.assertTrue(i1.name.startswith('INT/'))
        self.assertNotEqual(i1.name, i2.name)

        now = datetime(2026, 12, 5, 10, 0, 0)
        i1.write({'date_start': now, 'date_end': now + timedelta(hours=2)})
        self.assertAlmostEqual(i1.duration_hours, 2.0)

        with self.assertRaises(ValidationError):
            i1.write({'date_start': now, 'date_end': now - timedelta(hours=1)})

    def test_02_client_equipment_and_technician_constraints(self):
        # Client / équipement incohérent avec ticket
        with self.assertRaises(ValidationError):
            self.Intervention.create({
                'ticket_id': self.ticket_a.id,
                'client_id': self.client_b.id,
                'equipment_id': self.eq_b.id,
                'intervention_type_id': self.type_repair.id,
            })

        inter = self.Intervention.create({
            'ticket_id': self.ticket_a.id,
            'client_id': self.client_a.id,
            'equipment_id': self.eq_a.id,
            'intervention_type_id': self.type_repair.id,
            'technician_id': self.user_tech_1.id,
        })
        self.assertEqual(inter.technician_id, self.user_tech_1)

        # Technicien hors group_upt_technician refusé même par non-admin
        with self.assertRaises(ValidationError):
            inter.with_user(self.user_manager).write({'technician_id': self.user_stock.id})

    def test_03_workflow_controlled_and_state_protection(self):
        inter = self.Intervention.create({
            'ticket_id': self.ticket_a.id,
            'client_id': self.client_a.id,
            'equipment_id': self.eq_a.id,
            'intervention_type_id': self.type_repair.id,
        })
        with self.assertRaises(UserError):
            inter.write({'state': 'validated'})
        with self.assertRaises(UserError):
            inter.action_assign()

        inter.write({'technician_id': self.user_tech_1.id})
        inter.action_assign()
        self.assertEqual(inter.state, 'assigned')
        inter.action_start()
        self.assertEqual(inter.state, 'in_progress')
        inter.action_complete()
        self.assertEqual(inter.state, 'completed')

    def test_04_validation_guards_manager_and_fields(self):
        inter = self.Intervention.create({
            'ticket_id': self.ticket_a.id,
            'client_id': self.client_a.id,
            'equipment_id': self.eq_a.id,
            'intervention_type_id': self.type_repair.id,
            'technician_id': self.user_tech_1.id,
        })
        inter.action_assign()
        inter.action_start()
        inter.action_complete()
        inter.write({'diagnostic': 'Compresseur bloqué', 'work_done': 'Déblocage et test'})

        # Refusé au technicien
        with self.assertRaises(AccessError):
            inter.with_user(self.user_tech_1).action_validate()

        # Refusé sans diagnostic ou travaux
        inter.write({'diagnostic': False})
        with self.assertRaises(UserError):
            inter.with_user(self.user_manager).action_validate()

        inter.write({'diagnostic': 'Compresseur bloqué'})
        inter.with_user(self.user_manager).action_validate()
        self.assertEqual(inter.state, 'validated')
        self.assertEqual(inter.validated_by_id, self.user_manager)

    def test_05_ticket_resolve_blocked_until_validated(self):
        inter = self.Intervention.create({
            'ticket_id': self.ticket_a.id,
            'client_id': self.client_a.id,
            'equipment_id': self.eq_a.id,
            'intervention_type_id': self.type_repair.id,
            'technician_id': self.user_tech_1.id,
        })
        with self.assertRaises(UserError):
            self.ticket_a.action_resolve()

        inter.action_assign()
        inter.action_start()
        inter.action_complete()
        inter.write({'diagnostic': 'Fuite joint', 'work_done': 'Joint remplacé'})
        inter.with_user(self.user_manager).action_validate()

        self.ticket_a.action_resolve()
        self.assertEqual(self.ticket_a.stage_code, 'resolved')
        self.assertEqual(self.ticket_a.intervention_count, 1)
        tck_arch = self.Ticket.get_view(view_type='form')['arch']
        self.assertIn('action_view_interventions', tck_arch)

    def test_06_intervention_lines_and_total_cost(self):
        inter = self.Intervention.create({
            'ticket_id': self.ticket_a.id,
            'client_id': self.client_a.id,
            'equipment_id': self.eq_a.id,
            'intervention_type_id': self.type_repair.id,
            'technician_id': self.user_tech_1.id,
            'line_ids': [
                (0, 0, {'name': 'Déplacement', 'quantity': 1.0, 'unit_price': 200.0}),
                (0, 0, {'name': "Main d'œuvre", 'quantity': 2.0, 'unit_price': 300.0}),
            ],
        })
        self.assertEqual(inter.total_cost, 800.0)
        with self.assertRaises(ValidationError):
            inter.write({'line_ids': [(0, 0, {'name': 'Invalide', 'quantity': 0.0, 'unit_price': 10.0})]})

    def test_07_security_isolation_by_role(self):
        i_t1 = self.Intervention.with_user(self.user_manager).create({
            'ticket_id': self.ticket_a.id,
            'client_id': self.client_a.id,
            'equipment_id': self.eq_a.id,
            'intervention_type_id': self.type_repair.id,
            'technician_id': self.user_tech_1.id,
        })
        i_t2 = self.Intervention.with_user(self.user_manager).create({
            'client_id': self.client_b.id,
            'equipment_id': self.eq_b.id,
            'intervention_type_id': self.type_repair.id,
            'technician_id': self.user_tech_2.id,
        })

        mgr_res = self.Intervention.with_user(self.user_manager).search([('id', 'in', [i_t1.id, i_t2.id])])
        self.assertEqual(len(mgr_res), 2)

        t1_res = self.Intervention.with_user(self.user_tech_1).search([('id', 'in', [i_t1.id, i_t2.id])])
        self.assertEqual(t1_res, i_t1)
        with self.assertRaises(AccessError):
            i_t2.with_user(self.user_tech_1).read(['name'])

        with self.assertRaises(AccessError):
            self.Intervention.with_user(self.user_plain).search([])

    def test_08_report_qweb_html_with_legal_mentions(self):
        self.env.company.write({
            'company_registry': '001234567000089',
            'upt_rc': 'RC-TEST-999',
            'upt_if': '88776655',
        })
        inter = self.Intervention.create({
            'ticket_id': self.ticket_a.id,
            'client_id': self.client_a.id,
            'equipment_id': self.eq_a.id,
            'intervention_type_id': self.type_repair.id,
            'technician_id': self.user_tech_1.id,
            'diagnostic': 'Carte puissance HS',
            'work_done': 'Remplacement carte et essais',
            'line_ids': [(0, 0, {'name': 'Déplacement', 'quantity': 1.0, 'unit_price': 300.0})],
        })
        inter.action_assign()
        inter.action_start()
        inter.action_complete()
        inter.with_user(self.user_manager).action_validate()

        report_name = 'upt_field_service.report_intervention_document'
        html, fmt = self.env['ir.actions.report']._render_qweb_html(report_name, [inter.id])
        self.assertEqual(fmt, 'html')
        html_text = html.decode('utf-8')
        self.assertIn(inter.name, html_text)
        self.assertIn('001234567000089', html_text)
        self.assertIn('RC-TEST-999', html_text)
        self.assertIn('88776655', html_text)
        self.assertIn('Carte puissance HS', html_text)
        self.assertIn('Remplacement carte et essais', html_text)
