from datetime import date, datetime

from psycopg2 import IntegrityError

from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests.common import TransactionCase, tagged
from odoo.tools import mute_logger


@tagged('post_install', '-at_install')
class TestUptContract(TransactionCase):
    """Tests des règles critiques de upt_contract (AC-09, couverture contrat, quotas)."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Contract = cls.env['upt.contract']
        cls.Plan = cls.env['upt.maintenance.plan']
        cls.Schedule = cls.env['upt.maintenance.schedule']
        cls.Ticket = cls.env['upt.ticket']
        cls.Intervention = cls.env['upt.intervention']
        cls.Equipment = cls.env['maintenance.equipment']
        cls.Partner = cls.env['res.partner']
        cls.Users = cls.env['res.users']

        cls.type_breakdown = cls.env.ref('upt_helpdesk.ticket_type_breakdown')
        cls.type_preventive = cls.env.ref('upt_field_service.intervention_type_preventive')

        cls.user_tech = cls._create_user('ctr_tech', 'upt_core.group_upt_technician')
        cls.user_sales = cls._create_user('ctr_sales', 'upt_core.group_upt_sales_user')
        cls.user_manager = cls._create_user('ctr_mgr', 'upt_core.group_upt_manager')
        cls.user_plain = cls._create_user('ctr_plain', 'base.group_user')

        cls.client_a = cls.Partner.create({'name': 'Hôtel Contrat SA', 'is_company': True})
        cls.client_b = cls.Partner.create({'name': 'Usine Autre Client', 'is_company': True})
        cls.eq_a1 = cls.Equipment.create({
            'name': 'Split 1 Contrat',
            'client_id': cls.client_a.id,
            'state': 'active',
        })
        cls.eq_a2 = cls.Equipment.create({
            'name': 'Split 2 Contrat',
            'client_id': cls.client_a.id,
            'state': 'active',
        })
        cls.eq_b = cls.Equipment.create({
            'name': 'Équipement Client B',
            'client_id': cls.client_b.id,
            'state': 'active',
        })

    @classmethod
    def _create_user(cls, login, group_xmlid):
        group = cls.env.ref(group_xmlid)
        return cls.Users.create({
            'name': f'Test {login}',
            'login': login,
            'email': f'{login}@uptime.test',
            'groups_id': [(6, 0, [group.id])],
        })

    def test_01_sequence_and_date_quota_constraints(self):
        c1 = self.Contract.create({
            'client_id': self.client_a.id,
            'date_start': date(2026, 1, 1),
            'date_end': date(2026, 12, 31),
            'included_interventions': 4,
        })
        self.assertTrue(c1.name.startswith('CTR/'))

        with self.assertRaises(ValidationError):
            self.Contract.create({
                'client_id': self.client_a.id,
                'date_start': date(2026, 12, 31),
                'date_end': date(2026, 1, 1),
            })

        with self.assertRaises(ValidationError):
            self.Contract.create({
                'client_id': self.client_a.id,
                'date_start': date(2026, 1, 1),
                'date_end': date(2026, 12, 31),
                'included_interventions': -1,
            })

    def test_02_contract_line_client_coherence_and_state_guard(self):
        contract = self.Contract.create({
            'client_id': self.client_a.id,
            'date_start': date(2026, 1, 1),
            'date_end': date(2026, 12, 31),
        })
        with self.assertRaises(ValidationError):
            contract.write({'line_ids': [(0, 0, {'equipment_id': self.eq_b.id})]})

        with self.assertRaises(UserError):
            contract.write({'state': 'active'})

        contract.action_activate()
        self.assertEqual(contract.state, 'active')

    def test_03_schedule_uniqueness_constraint_ac09(self):
        contract = self.Contract.create({
            'client_id': self.client_a.id,
            'date_start': date(2026, 1, 1),
            'date_end': date(2026, 12, 31),
            'line_ids': [(0, 0, {'equipment_id': self.eq_a1.id})],
        })
        plan = self.Plan.create({
            'name': 'Plan Unique',
            'contract_id': contract.id,
            'intervention_type_id': self.type_preventive.id,
        })
        self.Schedule.create({
            'plan_id': plan.id,
            'equipment_id': self.eq_a1.id,
            'due_date': date(2026, 6, 1),
        })
        with self.assertRaises(IntegrityError), mute_logger('odoo.sql_db'):
            with self.env.cr.savepoint():
                self.Schedule.create({
                    'plan_id': plan.id,
                    'equipment_id': self.eq_a1.id,
                    'due_date': date(2026, 6, 1),
                })

    def test_04_generate_schedules_and_cron_idempotent_ac09(self):
        contract = self.Contract.create({
            'client_id': self.client_a.id,
            'date_start': date(2026, 1, 1),
            'date_end': date(2026, 12, 31),
            'visit_frequency': 'semiannual',
            'line_ids': [
                (0, 0, {'equipment_id': self.eq_a1.id}),
                (0, 0, {'equipment_id': self.eq_a2.id}),
            ],
        })
        contract.action_activate()
        plan = self.Plan.create({
            'name': 'Plan Semestriel',
            'contract_id': contract.id,
            'intervention_type_id': self.type_preventive.id,
            'technician_id': self.user_tech.id,
            'lead_days': 7,
        })
        # 2 visites (01/01 et 01/07) × 2 équipements = 4 échéances ; rappel idempotent
        plan.action_generate_schedules()
        plan.action_generate_schedules()
        self.assertEqual(len(plan.schedule_ids), 4)

        # Cron à J-5 de 2026-01-01 : génère uniquement les 2 échéances de janvier
        self.Schedule._cron_generate_preventive_interventions(reference_date=date(2025, 12, 28))
        gen_jan = plan.schedule_ids.filtered(lambda s: s.state == 'generated')
        self.assertEqual(len(gen_jan), 2)
        self.assertTrue(all(s.intervention_id.state == 'assigned' for s in gen_jan))

        # Relance du cron au même jour : AUCUN doublon (AC-09)
        count_before = self.Intervention.search_count([('equipment_id', 'in', [self.eq_a1.id, self.eq_a2.id])])
        self.Schedule._cron_generate_preventive_interventions(reference_date=date(2025, 12, 28))
        count_after = self.Intervention.search_count([('equipment_id', 'in', [self.eq_a1.id, self.eq_a2.id])])
        self.assertEqual(count_before, count_after)

    def test_05_ticket_coverage_contract_and_quota_exhaustion(self):
        contract = self.Contract.create({
            'client_id': self.client_a.id,
            'date_start': date(2026, 1, 1),
            'date_end': date(2026, 12, 31),
            'coverage_type': 'preventive_corrective',
            'included_interventions': 1,
            'line_ids': [(0, 0, {'equipment_id': self.eq_a1.id})],
        })
        contract.action_activate()

        # 1er ticket : quota = 1 -> couvert par contrat
        t1 = self.Ticket.create({
            'subject': 'Panne 1 sous contrat',
            'client_id': self.client_a.id,
            'equipment_id': self.eq_a1.id,
            'ticket_type_id': self.type_breakdown.id,
            'date_declared': datetime(2026, 4, 10, 10, 0, 0),
        })
        self.assertEqual(t1.coverage, 'contract')
        self.assertEqual(t1.contract_id, contract)
        self.assertEqual(contract.used_interventions, 1)
        self.assertEqual(contract.remaining_interventions, 0)

        # 2e ticket : quota épuisé -> bascule sur billable (ou warranty si garantie valide)
        t2 = self.Ticket.create({
            'subject': 'Panne 2 hors quota',
            'client_id': self.client_a.id,
            'equipment_id': self.eq_a1.id,
            'ticket_type_id': self.type_breakdown.id,
            'date_declared': datetime(2026, 5, 10, 10, 0, 0),
        })
        self.assertEqual(t2.coverage, 'billable')
        self.assertFalse(t2.contract_id)

    def test_06_preventive_only_contract_does_not_cover_corrective_ticket(self):
        contract = self.Contract.create({
            'client_id': self.client_a.id,
            'date_start': date(2026, 1, 1),
            'date_end': date(2026, 12, 31),
            'coverage_type': 'preventive',
            'included_interventions': 5,
            'line_ids': [(0, 0, {'equipment_id': self.eq_a1.id})],
        })
        contract.action_activate()

        ticket = self.Ticket.create({
            'subject': 'Panne corrective sur contrat préventif seul',
            'client_id': self.client_a.id,
            'equipment_id': self.eq_a1.id,
            'ticket_type_id': self.type_breakdown.id,
            'date_declared': datetime(2026, 4, 10, 10, 0, 0),
        })
        self.assertEqual(ticket.coverage, 'billable')
        self.assertFalse(ticket.contract_id)

    def test_07_role_permissions_sales_manager_tech_plain(self):
        # Commercial peut créer/activer un contrat
        contract = self.Contract.with_user(self.user_sales).create({
            'client_id': self.client_a.id,
            'date_start': date(2026, 1, 1),
            'date_end': date(2026, 12, 31),
        })
        contract.with_user(self.user_sales).action_activate()
        self.assertEqual(contract.state, 'active')

        # Technicien lit mais ne peut ni créer ni modifier
        self.assertEqual(contract.with_user(self.user_tech).name, contract.name)
        with self.assertRaises(AccessError):
            self.Contract.with_user(self.user_tech).create({
                'client_id': self.client_a.id,
                'date_start': date(2026, 1, 1),
                'date_end': date(2026, 12, 31),
            })

        # Utilisateur sans groupe upt_* : aucun accès
        with self.assertRaises(AccessError):
            self.Contract.with_user(self.user_plain).search([])

    def test_08_contract_coverage_fallback_to_warranty(self):
        eq_war = self.Equipment.create({
            'name': 'Chiller Sous Garantie + Contrat Épuisé',
            'client_id': self.client_a.id,
            'warranty_start_date': date(2026, 1, 1),
            'warranty_date': date(2026, 12, 31),
            'state': 'active',
        })
        contract = self.Contract.create({
            'client_id': self.client_a.id,
            'date_start': date(2026, 1, 1),
            'date_end': date(2026, 12, 31),
            'coverage_type': 'preventive_corrective',
            'included_interventions': 0,
            'line_ids': [(0, 0, {'equipment_id': eq_war.id})],
        })
        contract.action_activate()

        ticket = self.Ticket.create({
            'subject': 'Fallback garantie quand quota 0',
            'client_id': self.client_a.id,
            'equipment_id': eq_war.id,
            'ticket_type_id': self.type_breakdown.id,
            'date_declared': datetime(2026, 6, 1, 10, 0, 0),
        })
        self.assertEqual(ticket.coverage, 'warranty')
        self.assertFalse(ticket.contract_id)
