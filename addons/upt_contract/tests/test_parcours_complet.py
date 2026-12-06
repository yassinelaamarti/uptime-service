from datetime import date, datetime

from odoo.tests.common import TransactionCase, tagged


@tagged('post_install', '-at_install')
class TestParcoursComplet(TransactionCase):
    """Test de bout en bout prouvant le critère complet du CdC §12 (UC-01 / UC-02 / UC-04)."""

    def test_01_parcours_sav_garantie_et_cas_facturable_devis(self):
        if 'picking_id' not in self.env['upt.intervention']._fields:
            self.skipTest("upt_stock requis pour le parcours complet stock + devis.")

        Partner = self.env['res.partner']
        Equipment = self.env['maintenance.equipment']
        Ticket = self.env['upt.ticket']
        Intervention = self.env['upt.intervention']
        Product = self.env['product.product']
        Quant = self.env['stock.quant']
        Users = self.env['res.users']

        mgr_group = self.env.ref('upt_core.group_upt_manager')
        tech_group = self.env.ref('upt_core.group_upt_technician')
        sales_group = self.env.ref('upt_core.group_upt_sales_user')

        user_mgr = Users.create({
            'name': 'Parcours Manager',
            'login': 'parcours_mgr',
            'email': 'pmgr@uptime.test',
            'groups_id': [(6, 0, [mgr_group.id])],
        })
        user_tech = Users.create({
            'name': 'Parcours Tech',
            'login': 'parcours_tech',
            'email': 'ptech@uptime.test',
            'groups_id': [(6, 0, [tech_group.id])],
        })
        user_sales = Users.create({
            'name': 'Parcours Sales',
            'login': 'parcours_sales',
            'email': 'psales@uptime.test',
            'groups_id': [(6, 0, [sales_group.id])],
        })

        warehouse = self.env.ref('stock.warehouse0')
        stock_loc = warehouse.lot_stock_id
        part_new = Product.create({
            'name': 'Compresseur Parcours',
            'type': 'consu',
            'is_storable': True,
            'list_price': 5000.0,
        })
        part_defective = Product.create({
            'name': 'Compresseur HS Parcours',
            'type': 'consu',
            'is_storable': True,
            'list_price': 0.0,
        })
        Quant._update_available_quantity(part_new, stock_loc, 10.0)

        client = Partner.create({'name': 'Client Parcours Maroc', 'is_company': True})
        cat_hvac = self.env.ref('upt_core.upt_category_climatisation')
        type_complaint = self.env.ref('upt_helpdesk.ticket_type_complaint')
        type_breakdown = self.env.ref('upt_helpdesk.ticket_type_breakdown')
        type_repair = self.env.ref('upt_field_service.intervention_type_repair')

        # ------------------------------------------------------------------
        # CAS 1 : Équipement sous garantie -> réclamation -> intervention ->
        #         conso + retour -> validation -> résolution -> clôture AC-12
        # ------------------------------------------------------------------
        eq_warranty = Equipment.with_user(user_mgr).create({
            'name': 'VRV Parcours Garantie',
            'category_id': cat_hvac.id,
            'client_id': client.id,
            'serial_no': 'PARC-WAR-001',
            'warranty_start_date': date(2026, 1, 1),
            'warranty_date': date(2026, 12, 31),
            'state': 'active',
        })
        self.assertEqual(eq_warranty.warranty_status, 'valid')

        ticket_war = Ticket.with_user(user_mgr).create({
            'subject': 'Défaut compresseur sous garantie',
            'client_id': client.id,
            'equipment_id': eq_warranty.id,
            'ticket_type_id': type_complaint.id,
            'date_declared': datetime(2026, 6, 15, 10, 0, 0),
            'priority': '2',
        })
        self.assertEqual(ticket_war.coverage, 'warranty')

        ticket_war.with_user(user_mgr).action_qualify()
        ticket_war.with_user(user_mgr).write({'technician_id': user_tech.id})
        ticket_war.with_user(user_mgr).action_assign()
        ticket_war.with_user(user_tech).action_start()

        inter_war = Intervention.with_user(user_mgr).create({
            'ticket_id': ticket_war.id,
            'client_id': client.id,
            'equipment_id': eq_warranty.id,
            'intervention_type_id': type_repair.id,
            'technician_id': user_tech.id,
        })
        inter_war.with_user(user_mgr).action_assign()
        inter_war.with_user(user_tech).action_start()
        inter_war.with_user(user_tech).write({
            'diagnostic': 'Défaut fabrication compresseur',
            'work_done': 'Remplacement compresseur sous garantie',
            'line_ids': [
                (0, 0, {
                    'line_type': 'part',
                    'product_id': part_new.id,
                    'name': part_new.name,
                    'quantity': 1.0,
                    'unit_price': 5000.0,
                }),
                (0, 0, {
                    'line_type': 'return',
                    'product_id': part_defective.id,
                    'name': part_defective.name,
                    'quantity': 1.0,
                    'return_reason': 'Grippage interne usine',
                }),
            ],
        })
        inter_war.with_user(user_tech).action_complete()

        qty_new_before = part_new.with_context(location=stock_loc.id).qty_available
        qty_def_before = part_defective.with_context(location=stock_loc.id).qty_available
        inter_war.with_user(user_mgr).action_validate()

        self.assertEqual(inter_war.state, 'validated')
        self.assertEqual(len(inter_war.picking_id.move_ids), 1)
        self.assertEqual(inter_war.picking_id.state, 'done')
        self.assertEqual(inter_war.return_picking_id.state, 'done')
        self.assertAlmostEqual(part_new.with_context(location=stock_loc.id).qty_available, qty_new_before - 1.0)
        self.assertAlmostEqual(part_defective.with_context(location=stock_loc.id).qty_available, qty_def_before + 1.0)

        ticket_war.with_user(user_tech).action_resolve()
        self.assertEqual(ticket_war.stage_code, 'resolved')

        ticket_war.with_user(user_mgr).write({
            'resolution': 'Compresseur remplacé sous garantie et pièce défectueuse retournée.',
            'complaint_decision': 'replacement',
            'satisfaction_rating': 5,
        })
        ticket_war.with_user(user_mgr).action_close()
        self.assertEqual(ticket_war.stage_code, 'closed')

        # ------------------------------------------------------------------
        # CAS 2 : Équipement hors garantie -> ticket facturable -> devis TVA 20 %
        # ------------------------------------------------------------------
        eq_billable = Equipment.with_user(user_mgr).create({
            'name': 'Chiller Parcours Facturable',
            'category_id': cat_hvac.id,
            'client_id': client.id,
            'serial_no': 'PARC-BILL-002',
            'state': 'active',
        })
        ticket_bill = Ticket.with_user(user_mgr).create({
            'subject': 'Fuite fluide hors garantie',
            'client_id': client.id,
            'equipment_id': eq_billable.id,
            'ticket_type_id': type_breakdown.id,
            'priority': '1',
        })
        self.assertEqual(ticket_bill.coverage, 'billable')
        ticket_bill.with_user(user_mgr).action_qualify()
        ticket_bill.with_user(user_mgr).write({'technician_id': user_tech.id})
        ticket_bill.with_user(user_mgr).action_assign()
        ticket_bill.with_user(user_tech).action_start()

        inter_bill = Intervention.with_user(user_mgr).create({
            'ticket_id': ticket_bill.id,
            'client_id': client.id,
            'equipment_id': eq_billable.id,
            'intervention_type_id': type_repair.id,
            'technician_id': user_tech.id,
            'diagnostic': 'Raccord endommagé',
            'work_done': 'Remplacement et recharge',
            'line_ids': [
                (0, 0, {'line_type': 'service', 'name': "Main d'œuvre", 'quantity': 2.0, 'unit_price': 400.0}),
                (0, 0, {
                    'line_type': 'part',
                    'product_id': part_new.id,
                    'name': part_new.name,
                    'quantity': 1.0,
                    'unit_price': 5000.0,
                }),
            ],
        })
        inter_bill.with_user(user_mgr).action_assign()
        inter_bill.with_user(user_tech).action_start()
        inter_bill.with_user(user_tech).action_complete()
        inter_bill.with_user(user_mgr).action_validate()

        inter_bill.with_user(user_sales).action_create_sale_order()
        quote = inter_bill.sale_order_id
        self.assertTrue(quote)
        self.assertEqual(quote.state, 'draft')
        self.assertAlmostEqual(quote.amount_untaxed, 5800.0)
        self.assertAlmostEqual(quote.amount_tax, 1160.0)
        self.assertAlmostEqual(quote.amount_total, 6960.0)
