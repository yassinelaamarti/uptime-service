from datetime import date, datetime, timedelta

from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests.common import TransactionCase, tagged


@tagged('post_install', '-at_install')
class TestUptHelpdesk(TransactionCase):
    """Tests des règles critiques de upt_helpdesk."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Ticket = cls.env['upt.ticket']
        cls.Equipment = cls.env['maintenance.equipment']
        cls.Partner = cls.env['res.partner']
        cls.Users = cls.env['res.users']
        cls.Calendar = cls.env['resource.calendar']
        cls.Policy = cls.env['upt.sla.policy']

        cls.type_breakdown = cls.env.ref('upt_helpdesk.ticket_type_breakdown')
        cls.type_complaint = cls.env.ref('upt_helpdesk.ticket_type_complaint')
        cls.default_policy = cls.env.ref('upt_helpdesk.sla_policy_default')

        cls.client_a = cls.Partner.create({'name': 'Client A SAS', 'is_company': True})
        cls.client_b = cls.Partner.create({'name': 'Client B SARL', 'is_company': True})

        cls.eq_a = cls.Equipment.create({
            'name': 'Chiller A',
            'client_id': cls.client_a.id,
            'warranty_start_date': date(2026, 1, 1),
            'warranty_date': date(2026, 12, 31),
            'state': 'active',
        })

        cls.user_tech_1 = cls._create_user('hd_tech1', 'upt_core.group_upt_technician')
        cls.user_tech_2 = cls._create_user('hd_tech2', 'upt_core.group_upt_technician')
        cls.user_stock = cls._create_user('hd_stock', 'upt_core.group_upt_stock_user')
        cls.user_manager = cls._create_user('hd_mgr', 'upt_core.group_upt_manager')
        cls.user_plain = cls._create_user('hd_plain', 'base.group_user')

        # Calendrier ouvré en fuseau Africa/Casablanca (UTC+1 hors Ramadan) : L-V 08:00-12:00 / 13:00-17:00
        cls.cal_casablanca = cls.Calendar.create({
            'name': 'Calendrier Casablanca 8h-17h',
            'tz': 'Africa/Casablanca',
            'attendance_ids': [
                (0, 0, {'name': 'Lun M', 'dayofweek': '0', 'hour_from': 8, 'hour_to': 12, 'day_period': 'morning'}),
                (0, 0, {'name': 'Lun A', 'dayofweek': '0', 'hour_from': 13, 'hour_to': 17, 'day_period': 'afternoon'}),
                (0, 0, {'name': 'Mar M', 'dayofweek': '1', 'hour_from': 8, 'hour_to': 12, 'day_period': 'morning'}),
                (0, 0, {'name': 'Mar A', 'dayofweek': '1', 'hour_from': 13, 'hour_to': 17, 'day_period': 'afternoon'}),
                (0, 0, {'name': 'Mer M', 'dayofweek': '2', 'hour_from': 8, 'hour_to': 12, 'day_period': 'morning'}),
                (0, 0, {'name': 'Mer A', 'dayofweek': '2', 'hour_from': 13, 'hour_to': 17, 'day_period': 'afternoon'}),
                (0, 0, {'name': 'Jeu M', 'dayofweek': '3', 'hour_from': 8, 'hour_to': 12, 'day_period': 'morning'}),
                (0, 0, {'name': 'Jeu A', 'dayofweek': '3', 'hour_from': 13, 'hour_to': 17, 'day_period': 'afternoon'}),
                (0, 0, {'name': 'Ven M', 'dayofweek': '4', 'hour_from': 8, 'hour_to': 12, 'day_period': 'morning'}),
                (0, 0, {'name': 'Ven A', 'dayofweek': '4', 'hour_from': 13, 'hour_to': 17, 'day_period': 'afternoon'}),
            ],
        })
        cls.policy_casablanca = cls.Policy.create({
            'name': 'Politique Casablanca',
            'is_default': False,
            'calendar_id': cls.cal_casablanca.id,
            'at_risk_threshold': 80,
            'line_ids': [
                (0, 0, {'priority': '3', 'response_hours': 1.0, 'resolution_hours': 4.0}),
                (0, 0, {'priority': '2', 'response_hours': 2.0, 'resolution_hours': 8.0}),
                (0, 0, {'priority': '1', 'response_hours': 4.0, 'resolution_hours': 24.0}),
                (0, 0, {'priority': '0', 'response_hours': 8.0, 'resolution_hours': 72.0}),
            ],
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

    def test_01_sequence_and_client_equipment_coherence(self):
        t1 = self.Ticket.create({
            'subject': 'Panne 1',
            'client_id': self.client_a.id,
            'equipment_id': self.eq_a.id,
            'ticket_type_id': self.type_breakdown.id,
        })
        t2 = self.Ticket.create({
            'subject': 'Panne 2',
            'client_id': self.client_a.id,
            'equipment_id': self.eq_a.id,
            'ticket_type_id': self.type_breakdown.id,
        })
        self.assertTrue(t1.name.startswith('TCK/'))
        self.assertNotEqual(t1.name, t2.name)

        # Incohérence client ticket vs client équipement
        with self.assertRaises(ValidationError):
            self.Ticket.create({
                'subject': 'Client incohérent',
                'client_id': self.client_b.id,
                'equipment_id': self.eq_a.id,
                'ticket_type_id': self.type_breakdown.id,
            })

    def test_02_technician_group_constraint_non_admin(self):
        TicketMgr = self.Ticket.with_user(self.user_manager)
        ticket = TicketMgr.create({
            'subject': 'Test tech valid',
            'client_id': self.client_a.id,
            'equipment_id': self.eq_a.id,
            'ticket_type_id': self.type_breakdown.id,
            'technician_id': self.user_tech_1.id,
        })
        self.assertEqual(ticket.technician_id, self.user_tech_1)

        # Magasinier (hors group_upt_technician) rejeté même depuis un compte non admin
        with self.assertRaises(ValidationError):
            ticket.write({'technician_id': self.user_stock.id})

    def test_03_sla_casablanca_friday_and_priority_recalc(self):
        # Vendredi 03/07/2026 à 20:00 Casablanca (UTC+1 en été dans tzdata) = 19:00 UTC
        friday_evening_utc = datetime(2026, 7, 3, 19, 0, 0)
        ticket = self.Ticket.create({
            'subject': 'Panne vendredi soir',
            'client_id': self.client_a.id,
            'equipment_id': self.eq_a.id,
            'ticket_type_id': self.type_breakdown.id,
            'priority': '1',  # Normale : 4h prise en charge, 24h résolution
            'date_declared': friday_evening_utc,
            'sla_policy_id': self.policy_casablanca.id,
        })
        # Lundi 06/07/2026 08:00 Casablanca (07:00 UTC) + 4h = 12:00 Casablanca = 11:00 UTC
        self.assertEqual(ticket.sla_response_deadline, datetime(2026, 7, 6, 11, 0, 0))
        # 24h ouvrées (8h lun + 8h mar + 8h mer) -> Mercredi 08/07/2026 17:00 Casablanca = 16:00 UTC
        self.assertEqual(ticket.sla_resolution_deadline, datetime(2026, 7, 8, 16, 0, 0))

        # Changement de priorité : recalcul depuis date_declared
        ticket.write({'priority': '3'})  # Critique : 1h prise en charge, 4h résolution
        self.assertEqual(ticket.sla_response_deadline, datetime(2026, 7, 6, 8, 0, 0))
        self.assertEqual(ticket.sla_resolution_deadline, datetime(2026, 7, 6, 11, 0, 0))

        # Un vieux ticket passé en Critique devient immédiatement 'late'
        old_dt = fields_now_minus(days=5)
        old_ticket = self.Ticket.create({
            'subject': 'Vieux ticket',
            'client_id': self.client_a.id,
            'equipment_id': self.eq_a.id,
            'ticket_type_id': self.type_breakdown.id,
            'priority': '0',  # Basse (72h)
            'date_declared': old_dt,
            'sla_policy_id': self.policy_casablanca.id,
        })
        old_ticket.write({'priority': '3'})
        self.assertEqual(old_ticket.sla_status, 'late')

    def test_04_sla_measurement_search_and_cron_idempotency(self):
        # Lundi 06/07/2026 08:00 Casablanca (UTC+1) = 07:00 UTC
        now = datetime(2026, 7, 6, 10, 0, 0)  # 11:00 Casablanca
        declared_utc = datetime(2026, 7, 6, 7, 0, 0)
        t_late = self.Ticket.create({
            'subject': 'Ticket en retard',
            'client_id': self.client_a.id,
            'equipment_id': self.eq_a.id,
            'ticket_type_id': self.type_breakdown.id,
            'priority': '3',
            'date_declared': declared_utc,
            'sla_policy_id': self.policy_casablanca.id,
            'responsible_id': self.user_manager.id,
        })
        # À 10:00 UTC (3h après 07:00 UTC) : response_deadline était 08:00 UTC -> en retard
        self.assertEqual(t_late._get_sla_status_at(now), 'late')

        # Ticket à risque (87,5 % consommés >= 80 %) : prise en charge faite à 07:30 UTC, résolution 11:00 UTC (4h)
        t_risk = self.Ticket.create({
            'subject': 'Ticket à risque',
            'client_id': self.client_a.id,
            'equipment_id': self.eq_a.id,
            'ticket_type_id': self.type_breakdown.id,
            'priority': '3',
            'date_declared': declared_utc,
            'sla_policy_id': self.policy_casablanca.id,
            'responsible_id': self.user_manager.id,
            'technician_id': self.user_tech_1.id,
        })
        t_risk.action_qualify()
        t_risk.action_assign()
        t_risk.write({'response_date': datetime(2026, 7, 6, 7, 30, 0)})
        self.assertEqual(t_risk._get_sla_status_at(datetime(2026, 7, 6, 10, 30, 0)), 'at_risk')

        # Mesure du respect avec response_date / resolution_date (pas close_date)
        t_met = self.Ticket.create({
            'subject': 'SLA respecté avant clôture tardive',
            'client_id': self.client_a.id,
            'equipment_id': self.eq_a.id,
            'ticket_type_id': self.type_breakdown.id,
            'priority': '3',
            'date_declared': declared_utc,
            'sla_policy_id': self.policy_casablanca.id,
            'technician_id': self.user_tech_1.id,
            'resolution': 'Réparé dans les temps',
        })
        t_met.action_qualify()
        t_met.action_assign()
        t_met.action_start()
        t_met.action_resolve()
        t_met.write({
            'response_date': datetime(2026, 7, 6, 7, 30, 0),
            'resolution_date': datetime(2026, 7, 6, 10, 0, 0),
        })
        t_met.action_close()
        t_met.write({'close_date': datetime(2026, 7, 20, 12, 0, 0)})
        self.assertEqual(t_met.sla_status, 'met')

        # Test du search sur sla_status ('late')
        past_ticket = self.Ticket.create({
            'subject': 'Filtre retard',
            'client_id': self.client_a.id,
            'equipment_id': self.eq_a.id,
            'ticket_type_id': self.type_breakdown.id,
            'priority': '3',
            'date_declared': fields_now_minus(days=2),
            'sla_policy_id': self.policy_casablanca.id,
        })
        found_late = self.Ticket.search([('sla_status', '=', 'late')])
        self.assertIn(past_ticket, found_late)
        self.assertNotIn(t_met, found_late)

        # Idempotence du cron SLA
        self.Ticket._cron_check_sla_deadlines(reference_dt=datetime(2026, 7, 6, 10, 30, 0))
        self.assertEqual(len(t_late.activity_ids), 1)
        self.assertEqual(len(t_risk.activity_ids), 1)
        self.assertTrue(t_late.late_notified)
        self.assertTrue(t_risk.at_risk_notified)

        # Deuxième exécution : aucune activité en double
        self.Ticket._cron_check_sla_deadlines(reference_dt=datetime(2026, 7, 6, 10, 30, 0))
        self.assertEqual(len(t_late.activity_ids), 1)
        self.assertEqual(len(t_risk.activity_ids), 1)

    def test_05_workflow_controlled_transitions_and_reopen(self):
        ticket = self.Ticket.create({
            'subject': 'Test workflow',
            'client_id': self.client_a.id,
            'equipment_id': self.eq_a.id,
            'ticket_type_id': self.type_breakdown.id,
        })
        # Écriture directe de stage_id interdite
        stage_closed = self.env.ref('upt_helpdesk.stage_closed')
        with self.assertRaises(UserError):
            ticket.write({'stage_id': stage_closed.id})

        # Affectation sans technicien refusée
        ticket.action_qualify()
        with self.assertRaises(UserError):
            ticket.action_assign()

        ticket.write({'technician_id': self.user_tech_1.id})
        ticket.action_assign()
        self.assertEqual(ticket.stage_code, 'assigned')
        self.assertTrue(ticket.response_date)

        ticket.action_start()
        ticket.action_wait_parts()
        self.assertEqual(ticket.stage_code, 'waiting_parts')
        ticket.action_start()
        ticket.action_resolve()
        self.assertEqual(ticket.stage_code, 'resolved')
        self.assertTrue(ticket.resolution_date)

        # Réouverture sans motif refusée
        with self.assertRaises(UserError):
            ticket.action_reopen()

        # Réouverture avec motif -> retour in_progress + resolution_date réinitialisée
        ticket.write({'reopen_reason': 'Panne réapparue après redémarrage'})
        ticket.action_reopen()
        self.assertEqual(ticket.stage_code, 'in_progress')
        self.assertFalse(ticket.resolution_date)

        # Clôture puis vérification état terminal
        ticket.action_resolve()
        ticket.write({'resolution': 'Carte remplacée et testée', 'satisfaction_rating': 5})
        ticket.action_close()
        self.assertEqual(ticket.stage_code, 'closed')
        with self.assertRaises(UserError):
            ticket.action_start()

    def test_06_close_guards_complaint_and_satisfaction(self):
        complaint = self.Ticket.create({
            'subject': 'Réclamation client',
            'client_id': self.client_a.id,
            'equipment_id': self.eq_a.id,
            'ticket_type_id': self.type_complaint.id,
            'technician_id': self.user_tech_1.id,
        })
        complaint.action_qualify()
        complaint.action_assign()
        complaint.action_start()
        complaint.action_resolve()

        # Sans résolution -> refusé
        with self.assertRaises(UserError):
            complaint.action_close()

        # Avec résolution mais sans décision SAV (AC-12) -> refusé
        complaint.write({'resolution': 'Constat effectué'})
        with self.assertRaises(UserError):
            complaint.action_close()

        # Note de satisfaction hors [1, 5] -> refusée
        with self.assertRaises(ValidationError):
            complaint.write({'satisfaction_rating': 6})

        complaint.write({'complaint_decision': 'replacement', 'satisfaction_rating': 4})
        complaint.action_close()
        self.assertEqual(complaint.stage_code, 'closed')

    def test_07_coverage_at_date_declared_and_manager_only(self):
        # eq_a sous garantie du 01/01/2026 au 31/12/2026
        t_in = self.Ticket.create({
            'subject': 'Sous garantie',
            'client_id': self.client_a.id,
            'equipment_id': self.eq_a.id,
            'ticket_type_id': self.type_breakdown.id,
            'date_declared': datetime(2026, 6, 15, 10, 0, 0),
            'technician_id': self.user_tech_1.id,
        })
        t_out = self.Ticket.create({
            'subject': 'Hors garantie',
            'client_id': self.client_a.id,
            'equipment_id': self.eq_a.id,
            'ticket_type_id': self.type_breakdown.id,
            'date_declared': datetime(2027, 1, 15, 10, 0, 0),
        })
        self.assertEqual(t_in.coverage, 'warranty')
        self.assertEqual(t_out.coverage, 'billable')

        # Même si la garantie de l'équipement est modifiée plus tard, le ticket garde sa couverture
        self.eq_a.write({'warranty_start_date': date(2025, 1, 1), 'warranty_date': date(2025, 12, 31)})
        self.assertEqual(t_in.coverage, 'warranty')

        # Seul le manager peut modifier la couverture (AC-11)
        with self.assertRaises(AccessError):
            t_in.with_user(self.user_tech_1).write({'coverage': 'billable'})
        t_in.with_user(self.user_manager).write({'coverage': 'billable'})
        self.assertEqual(t_in.coverage, 'billable')

    def test_08_security_isolation_and_notifications(self):
        t_tech1 = self.Ticket.with_user(self.user_manager).create({
            'subject': 'Ticket Tech 1',
            'client_id': self.client_a.id,
            'equipment_id': self.eq_a.id,
            'ticket_type_id': self.type_breakdown.id,
            'responsible_id': self.user_manager.id,
            'technician_id': self.user_tech_1.id,
        })
        t_tech2 = self.Ticket.with_user(self.user_manager).create({
            'subject': 'Ticket Tech 2',
            'client_id': self.client_a.id,
            'equipment_id': self.eq_a.id,
            'ticket_type_id': self.type_breakdown.id,
            'responsible_id': self.user_manager.id,
            'technician_id': self.user_tech_2.id,
        })

        # Notifications internes générées dans le chatter
        self.assertTrue(t_tech1.message_ids.filtered(lambda m: t_tech1.name in (m.body or '')))

        # Manager voit tout (malgré l'implication de group_upt_technician)
        mgr_tickets = self.Ticket.with_user(self.user_manager).search([('id', 'in', [t_tech1.id, t_tech2.id])])
        self.assertEqual(len(mgr_tickets), 2)

        # Technicien 1 ne voit que son ticket
        t1_visible = self.Ticket.with_user(self.user_tech_1).search([('id', 'in', [t_tech1.id, t_tech2.id])])
        self.assertEqual(t1_visible, t_tech1)
        with self.assertRaises(AccessError):
            t_tech2.with_user(self.user_tech_1).read(['subject'])

        # Utilisateur sans groupe upt_* : aucun accès
        with self.assertRaises(AccessError):
            self.Ticket.with_user(self.user_plain).search([])

    def test_09_equipment_smart_button(self):
        self.Ticket.create({
            'subject': 'Ticket équipement',
            'client_id': self.client_a.id,
            'equipment_id': self.eq_a.id,
            'ticket_type_id': self.type_breakdown.id,
        })
        self.eq_a.invalidate_recordset(['ticket_count'])
        self.assertGreaterEqual(self.eq_a.ticket_count, 1)
        action = self.eq_a.action_view_tickets()
        self.assertEqual(action['res_model'], 'upt.ticket')
        self.assertEqual(action['domain'], [('equipment_id', '=', self.eq_a.id)])
        eq_arch = self.Equipment.get_view(view_type='form')['arch']
        self.assertIn('action_view_tickets', eq_arch)


def fields_now_minus(days=0):
    return datetime.utcnow() - timedelta(days=days)
