from datetime import date

from odoo.exceptions import AccessError
from odoo.tests.common import TransactionCase, tagged


@tagged('post_install', '-at_install')
class TestSecurityAudit(TransactionCase):
    """Audit automatisé des ACL, Record Rules et gardes serveur (AC-08)."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Users = cls.env['res.users']
        cls.Partner = cls.env['res.partner']
        cls.Equipment = cls.env['maintenance.equipment']
        cls.Ticket = cls.env['upt.ticket']
        cls.Intervention = cls.env['upt.intervention']
        cls.Contract = cls.env['upt.contract']

        cls.group_tech = cls.env.ref('upt_core.group_upt_technician')
        cls.group_mgr = cls.env.ref('upt_core.group_upt_manager')

        cls.user_tech = cls._create_user('sec_tech', 'upt_core.group_upt_technician')
        cls.user_other_tech = cls._create_user('sec_tech2', 'upt_core.group_upt_technician')
        cls.user_mgr = cls._create_user('sec_mgr', 'upt_core.group_upt_manager')
        cls.user_plain = cls._create_user('sec_plain', 'base.group_user')

        cls.client = cls.Partner.create({'name': 'Client Audit Secu', 'is_company': True})
        cls.equipment = cls.Equipment.create({
            'name': 'Equipement Audit',
            'client_id': cls.client.id,
            'state': 'active',
        })
        cls.type_breakdown = cls.env.ref('upt_helpdesk.ticket_type_breakdown')
        cls.type_repair = cls.env.ref('upt_field_service.intervention_type_repair')

    @classmethod
    def _create_user(cls, login, group_xmlid):
        group = cls.env.ref(group_xmlid)
        return cls.Users.create({
            'name': f'Audit {login}',
            'login': login,
            'email': f'{login}@uptime.test',
            'groups_id': [(6, 0, [group.id])],
        })

    def test_01_all_models_have_acl_and_required_rules(self):
        all_models = [
            'maintenance.equipment',
            'res.company',
            'upt.ticket',
            'upt.ticket.stage',
            'upt.ticket.type',
            'upt.sla.policy',
            'upt.sla.line',
            'upt.intervention',
            'upt.intervention.type',
            'upt.intervention.line',
            'upt.contract',
            'upt.contract.line',
            'upt.maintenance.plan',
            'upt.maintenance.schedule',
        ]
        Access = self.env['ir.model.access']
        Rule = self.env['ir.rule']

        for model_name in all_models:
            acls = Access.search([('model_id.model', '=', model_name), ('active', '=', True)])
            self.assertTrue(acls, f"ACL manquante pour le modèle {model_name}")

        # Vérifier la règle explicite [(1, '=', 1)] pour group_upt_manager sur les modèles métier
        for model_name in (
            'maintenance.equipment',
            'upt.ticket',
            'upt.intervention',
            'upt.intervention.line',
            'upt.contract',
        ):
            mgr_rules = Rule.search([
                ('model_id.model', '=', model_name),
                ('groups', 'in', [self.group_mgr.id]),
                ('domain_force', '=', "[(1, '=', 1)]"),
                ('active', '=', True),
            ])
            self.assertTrue(mgr_rules, f"Règle manager [(1,'=',1)] manquante sur {model_name}")

        # Vérifier la règle technicien sur tickets, interventions et lignes
        for model_name in ('upt.ticket', 'upt.intervention', 'upt.intervention.line'):
            tech_rules = Rule.search([
                ('model_id.model', '=', model_name),
                ('groups', 'in', [self.group_tech.id]),
                ('active', '=', True),
            ])
            self.assertTrue(tech_rules, f"Règle technicien manquante sur {model_name}")

    def test_02_role_matrix_on_core_models(self):
        ticket_own = self.Ticket.with_user(self.user_mgr).create({
            'subject': 'Audit Ticket Own',
            'client_id': self.client.id,
            'equipment_id': self.equipment.id,
            'ticket_type_id': self.type_breakdown.id,
            'technician_id': self.user_tech.id,
        })
        ticket_other = self.Ticket.with_user(self.user_mgr).create({
            'subject': 'Audit Ticket Other',
            'client_id': self.client.id,
            'equipment_id': self.equipment.id,
            'ticket_type_id': self.type_breakdown.id,
            'technician_id': self.user_other_tech.id,
        })
        inter_own = self.Intervention.with_user(self.user_mgr).create({
            'ticket_id': ticket_own.id,
            'client_id': self.client.id,
            'equipment_id': self.equipment.id,
            'intervention_type_id': self.type_repair.id,
            'technician_id': self.user_tech.id,
        })
        inter_other = self.Intervention.with_user(self.user_mgr).create({
            'ticket_id': ticket_other.id,
            'client_id': self.client.id,
            'equipment_id': self.equipment.id,
            'intervention_type_id': self.type_repair.id,
            'technician_id': self.user_other_tech.id,
        })
        contract = self.Contract.with_user(self.user_mgr).create({
            'client_id': self.client.id,
            'date_start': date(2026, 1, 1),
            'date_end': date(2026, 12, 31),
        })

        # Manager voit tout sur tous les modèles
        self.assertEqual(len(self.Ticket.with_user(self.user_mgr).search([('id', 'in', [ticket_own.id, ticket_other.id])])), 2)
        self.assertEqual(len(self.Intervention.with_user(self.user_mgr).search([('id', 'in', [inter_own.id, inter_other.id])])), 2)
        self.assertIn(contract, self.Contract.with_user(self.user_mgr).search([]))

        # Technicien voit uniquement les siens, lit équipements/contrats, sans créer/supprimer
        self.assertEqual(self.Ticket.with_user(self.user_tech).search([('id', 'in', [ticket_own.id, ticket_other.id])]), ticket_own)
        self.assertEqual(self.Intervention.with_user(self.user_tech).search([('id', 'in', [inter_own.id, inter_other.id])]), inter_own)
        self.assertTrue(self.equipment.with_user(self.user_tech).name)
        self.assertTrue(contract.with_user(self.user_tech).name)
        with self.assertRaises(AccessError):
            self.Ticket.with_user(self.user_tech).create({
                'subject': 'Interdit', 'client_id': self.client.id, 'ticket_type_id': self.type_breakdown.id,
            })
        with self.assertRaises(AccessError):
            inter_own.with_user(self.user_tech).unlink()

        # Utilisateur sans groupe upt_* : aucun accès sur tickets, interventions, contrats
        for model in (self.Ticket, self.Intervention, self.Contract):
            with self.assertRaises(AccessError):
                model.with_user(self.user_plain).search([])

    def test_03_server_side_role_guards_on_actions(self):
        # Équipement : action_retire / action_set_draft refusés au technicien côté serveur
        with self.assertRaises(AccessError):
            self.equipment.with_user(self.user_tech).action_retire()
        with self.assertRaises(AccessError):
            self.equipment.with_user(self.user_tech).action_set_draft()

        # Ticket : action_qualify / action_assign / action_close refusés au technicien côté serveur
        ticket = self.Ticket.with_user(self.user_mgr).create({
            'subject': 'Audit Gardes Serveur',
            'client_id': self.client.id,
            'equipment_id': self.equipment.id,
            'ticket_type_id': self.type_breakdown.id,
            'technician_id': self.user_tech.id,
        })
        with self.assertRaises(AccessError):
            ticket.with_user(self.user_tech).action_qualify()
        ticket.with_user(self.user_mgr).action_qualify()
        with self.assertRaises(AccessError):
            ticket.with_user(self.user_tech).action_assign()
        ticket.with_user(self.user_mgr).action_assign()
        ticket.with_user(self.user_tech).action_start()
        ticket.with_user(self.user_tech).action_resolve()
        ticket.with_user(self.user_tech).write({'resolution': 'Tentative clôture technicien'})
        with self.assertRaises(AccessError):
            ticket.with_user(self.user_tech).action_close()

        # Intervention : action_assign et _process_stock_movements_on_validate refusés au technicien
        inter = self.Intervention.with_user(self.user_mgr).create({
            'ticket_id': ticket.id,
            'client_id': self.client.id,
            'equipment_id': self.equipment.id,
            'intervention_type_id': self.type_repair.id,
            'technician_id': self.user_tech.id,
        })
        with self.assertRaises(AccessError):
            inter.with_user(self.user_tech).action_assign()
        with self.assertRaises(AccessError):
            inter.with_user(self.user_tech)._process_stock_movements_on_validate()
