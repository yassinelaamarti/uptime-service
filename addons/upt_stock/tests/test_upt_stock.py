from datetime import date, datetime

from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests.common import TransactionCase, tagged


@tagged('post_install', '-at_install')
class TestUptStock(TransactionCase):
    """Tests des règles critiques de upt_stock (AC-06, AC-07)."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Product = cls.env['product.product']
        cls.Quant = cls.env['stock.quant']
        cls.Partner = cls.env['res.partner']
        cls.Equipment = cls.env['maintenance.equipment']
        cls.Ticket = cls.env['upt.ticket']
        cls.Intervention = cls.env['upt.intervention']
        cls.Users = cls.env['res.users']

        cls.warehouse = cls.env.ref('stock.warehouse0')
        cls.stock_loc = cls.warehouse.lot_stock_id
        cls.consumption_loc = cls.env.ref('upt_stock.stock_location_intervention_consumption')
        cls.type_repair = cls.env.ref('upt_field_service.intervention_type_repair')
        cls.ticket_type_breakdown = cls.env.ref('upt_helpdesk.ticket_type_breakdown')
        cls.ticket_type_complaint = cls.env.ref('upt_helpdesk.ticket_type_complaint')

        cls.user_tech = cls._create_user('st_tech', 'upt_core.group_upt_technician')
        cls.user_sales = cls._create_user('st_sales', 'upt_core.group_upt_sales_user')
        cls.user_stock = cls._create_user('st_stock', 'upt_core.group_upt_stock_user')
        cls.user_manager = cls._create_user('st_mgr', 'upt_core.group_upt_manager')
        cls.user_plain = cls._create_user('st_plain', 'base.group_user')

        cls.client = cls.Partner.create({'name': 'Client Stock SA', 'is_company': True})
        cls.eq_warranty = cls.Equipment.create({
            'name': 'VRV Sous Garantie',
            'client_id': cls.client.id,
            'warranty_start_date': date(2026, 1, 1),
            'warranty_date': date(2026, 12, 31),
            'state': 'active',
        })
        cls.eq_billable = cls.Equipment.create({
            'name': 'Chiller Hors Garantie',
            'client_id': cls.client.id,
            'state': 'active',
        })

        cls.part = cls.Product.create({
            'name': 'Compresseur Test',
            'type': 'consu',
            'is_storable': True,
            'list_price': 4500.0,
            'standard_price': 3000.0,
        })
        cls.defective_part = cls.Product.create({
            'name': 'Carte HS Retour',
            'type': 'consu',
            'is_storable': True,
            'list_price': 1000.0,
        })
        cls.Quant._update_available_quantity(cls.part, cls.stock_loc, 10.0)

    @classmethod
    def _create_user(cls, login, group_xmlid):
        group = cls.env.ref(group_xmlid)
        return cls.Users.create({
            'name': f'Test {login}',
            'login': login,
            'email': f'{login}@uptime.test',
            'groups_id': [(6, 0, [group.id])],
        })

    def _create_completed_intervention(self, ticket, lines):
        inter = self.Intervention.create({
            'ticket_id': ticket.id,
            'client_id': ticket.client_id.id,
            'equipment_id': ticket.equipment_id.id,
            'intervention_type_id': self.type_repair.id,
            'technician_id': self.user_tech.id,
            'diagnostic': 'Diagnostic effectué',
            'work_done': 'Remplacement effectué',
            'line_ids': lines,
        })
        inter.action_assign()
        inter.action_start()
        inter.action_complete()
        return inter

    def test_01_availability_check_blocks_insufficient_stock(self):
        ticket = self.Ticket.create({
            'subject': 'Ticket rupture',
            'client_id': self.client.id,
            'equipment_id': self.eq_billable.id,
            'ticket_type_id': self.ticket_type_breakdown.id,
        })
        inter = self._create_completed_intervention(ticket, [
            (0, 0, {'line_type': 'part', 'product_id': self.part.id, 'name': self.part.name, 'quantity': 25.0, 'unit_price': 4500.0}),
        ])
        with self.assertRaises(UserError):
            inter.with_user(self.user_manager).action_validate()
        self.assertEqual(inter.state, 'completed')

    def test_02_consumption_single_picking_idempotent_ac06(self):
        ticket = self.Ticket.create({
            'subject': 'Ticket conso',
            'client_id': self.client.id,
            'equipment_id': self.eq_billable.id,
            'ticket_type_id': self.ticket_type_breakdown.id,
        })
        inter = self._create_completed_intervention(ticket, [
            (0, 0, {'line_type': 'part', 'product_id': self.part.id, 'name': self.part.name, 'quantity': 3.0, 'unit_price': 4500.0}),
        ])
        qty_before = self.part.with_context(location=self.stock_loc.id).qty_available
        inter.with_user(self.user_manager).action_validate()
        self.assertEqual(inter.state, 'validated')
        self.assertTrue(inter.picking_id)
        self.assertEqual(inter.picking_id.state, 'done')
        self.assertEqual(inter.picking_id.location_dest_id, self.consumption_loc)
        qty_after = self.part.with_context(location=self.stock_loc.id).qty_available
        self.assertAlmostEqual(qty_after, qty_before - 3.0)

        picking_id = inter.picking_id.id
        inter._process_stock_movements_on_validate()
        self.assertEqual(inter.picking_id.id, picking_id)
        self.assertAlmostEqual(self.part.with_context(location=self.stock_loc.id).qty_available, qty_before - 3.0)

    def test_03_part_line_requires_product(self):
        ticket = self.Ticket.create({
            'subject': 'Ligne pièce sans produit',
            'client_id': self.client.id,
            'equipment_id': self.eq_billable.id,
            'ticket_type_id': self.ticket_type_breakdown.id,
        })
        with self.assertRaises(ValidationError):
            self._create_completed_intervention(ticket, [
                (0, 0, {'line_type': 'part', 'name': 'Pièce inconnue', 'quantity': 1.0}),
            ])

    def test_04_return_part_requires_reason_and_increases_stock(self):
        ticket = self.Ticket.create({
            'subject': 'Réclamation pièce défectueuse',
            'client_id': self.client.id,
            'equipment_id': self.eq_warranty.id,
            'ticket_type_id': self.ticket_type_complaint.id,
            'date_declared': datetime(2026, 6, 15, 10, 0, 0),
        })
        with self.assertRaises(ValidationError):
            self._create_completed_intervention(ticket, [
                (0, 0, {'line_type': 'return', 'product_id': self.defective_part.id, 'name': 'Retour HS', 'quantity': 1.0}),
            ])

        qty_part_before = self.part.with_context(location=self.stock_loc.id).qty_available
        qty_ret_before = self.defective_part.with_context(location=self.stock_loc.id).qty_available
        inter = self._create_completed_intervention(ticket, [
            (0, 0, {'line_type': 'part', 'product_id': self.part.id, 'name': 'Pièce neuve', 'quantity': 1.0, 'unit_price': 4500.0}),
            (0, 0, {
                'line_type': 'return',
                'product_id': self.defective_part.id,
                'name': 'Carte HS',
                'quantity': 1.0,
                'return_reason': 'Composant brûlé sous garantie',
            }),
        ])
        inter.with_user(self.user_manager).action_validate()
        self.assertTrue(inter.return_picking_id)
        self.assertEqual(inter.return_picking_id.location_dest_id, self.stock_loc)
        self.assertAlmostEqual(self.part.with_context(location=self.stock_loc.id).qty_available, qty_part_before - 1.0)
        self.assertAlmostEqual(self.defective_part.with_context(location=self.stock_loc.id).qty_available, qty_ret_before + 1.0)

    def test_05_quote_blocked_when_warranty_ac07(self):
        t_war = self.Ticket.create({
            'subject': 'Sous garantie',
            'client_id': self.client.id,
            'equipment_id': self.eq_warranty.id,
            'ticket_type_id': self.ticket_type_breakdown.id,
            'date_declared': datetime(2026, 6, 15, 10, 0, 0),
        })
        inter_war = self._create_completed_intervention(t_war, [
            (0, 0, {'line_type': 'part', 'product_id': self.part.id, 'name': self.part.name, 'quantity': 1.0, 'unit_price': 4500.0}),
        ])
        inter_war.with_user(self.user_manager).action_validate()
        with self.assertRaises(UserError):
            inter_war.with_user(self.user_sales).action_create_sale_order()

    def test_06_quote_created_draft_with_tva_20_when_billable(self):
        t_bill = self.Ticket.create({
            'subject': 'Facturable',
            'client_id': self.client.id,
            'equipment_id': self.eq_billable.id,
            'ticket_type_id': self.ticket_type_breakdown.id,
        })
        inter_bill = self._create_completed_intervention(t_bill, [
            (0, 0, {'line_type': 'service', 'name': "Main d'œuvre", 'quantity': 2.0, 'unit_price': 300.0}),
            (0, 0, {'line_type': 'part', 'product_id': self.part.id, 'name': self.part.name, 'quantity': 1.0, 'unit_price': 4500.0}),
        ])
        inter_bill.with_user(self.user_manager).action_validate()
        inter_bill.with_user(self.user_sales).action_create_sale_order()

        order = inter_bill.sale_order_id
        self.assertTrue(order)
        self.assertEqual(order.state, 'draft')
        self.assertEqual(len(order.order_line), 2)
        self.assertTrue(all(20.0 in l.tax_id.mapped('amount') for l in order.order_line))
        self.assertAlmostEqual(order.amount_untaxed, 5100.0)
        self.assertAlmostEqual(order.amount_tax, 1020.0)

        with self.assertRaises(UserError):
            inter_bill.with_user(self.user_sales).action_create_sale_order()

    def test_07_role_permissions_for_quote(self):
        t_bill = self.Ticket.create({
            'subject': 'Test rôles devis',
            'client_id': self.client.id,
            'equipment_id': self.eq_billable.id,
            'ticket_type_id': self.ticket_type_breakdown.id,
            'technician_id': self.user_tech.id,
        })
        inter = self._create_completed_intervention(t_bill, [
            (0, 0, {'line_type': 'service', 'name': 'Déplacement', 'quantity': 1.0, 'unit_price': 200.0}),
        ])
        inter.with_user(self.user_manager).action_validate()

        with self.assertRaises(AccessError):
            inter.with_user(self.user_tech).action_create_sale_order()
        with self.assertRaises(AccessError):
            inter.with_user(self.user_stock).action_create_sale_order()

    def test_08_role_isolation_stock_and_plain_user(self):
        # Magasinier accède au stock et en lecture aux interventions, pas de création
        self.assertTrue(self.part.with_user(self.user_stock).name)
        with self.assertRaises(AccessError):
            self.Intervention.with_user(self.user_plain).search([])
