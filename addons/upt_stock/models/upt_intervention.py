from collections import defaultdict

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError


class UptIntervention(models.Model):
    """Consommation de stock à la validation, retour de pièce et création de devis."""

    _inherit = 'upt.intervention'

    picking_id = fields.Many2one(
        comodel_name='stock.picking',
        string='Transfert de consommation',
        readonly=True,
        copy=False,
    )
    return_picking_id = fields.Many2one(
        comodel_name='stock.picking',
        string='Transfert de retour',
        readonly=True,
        copy=False,
    )
    sale_order_id = fields.Many2one(
        comodel_name='sale.order',
        string='Devis associé',
        readonly=True,
        copy=False,
    )
    coverage = fields.Selection(
        related='ticket_id.coverage',
        string='Couverture ticket',
        store=False,
    )

    # ------------------------------------------------------------------
    # Helpers stock et devis
    # ------------------------------------------------------------------
    def _get_source_warehouse(self):
        self.ensure_one()
        warehouse = self.env['stock.warehouse'].search([
            ('company_id', '=', self.company_id.id),
        ], limit=1)
        if not warehouse:
            warehouse = self.env.ref('stock.warehouse0', raise_if_not_found=False)
        if not warehouse:
            raise UserError(_("Aucun entrepôt configuré pour cette société."))
        return warehouse

    def _check_parts_availability(self, source_location):
        """Vérifie la quantité libre en stock avant validation (AC-06)."""
        self.ensure_one()
        required_by_product = defaultdict(float)
        for line in self.line_ids.filtered(lambda l: l.line_type == 'part' and l.product_id.is_storable):
            required_by_product[line.product_id] += line.quantity

        for product, req_qty in required_by_product.items():
            # sudo() justifié : le calcul de free_qty lit stock.move/stock.quant sans
            # accorder au responsable SAV des droits complets sur l'inventaire.
            free_qty = product.sudo().with_context(location=source_location.id).free_qty
            if req_qty > free_qty:
                raise UserError(
                    _(
                        "Stock insuffisant pour « %(prod)s » : demandé %(req).2f, libre %(free).2f.",
                        prod=product.display_name,
                        req=req_qty,
                        free=free_qty,
                    )
                )

    def _create_and_validate_picking(self, lines, src_loc, dest_loc, warehouse, origin):
        """Crée et valide un transfert stock.picking natif (un seul par sens, sans SQL direct)."""
        move_vals = []
        for line in lines:
            move_vals.append((0, 0, {
                'name': line.name or line.product_id.display_name,
                'product_id': line.product_id.id,
                'product_uom_qty': line.quantity,
                'product_uom': line.product_id.uom_id.id,
                'location_id': src_loc.id,
                'location_dest_id': dest_loc.id,
                'company_id': self.company_id.id,
            }))
        picking = self.env['stock.picking'].create({
            'picking_type_id': warehouse.int_type_id.id,
            'location_id': src_loc.id,
            'location_dest_id': dest_loc.id,
            'origin': origin,
            'partner_id': self.client_id.id,
            'company_id': self.company_id.id,
            'move_ids': move_vals,
        })
        picking.action_confirm()
        picking.action_assign()
        for move in picking.move_ids:
            move.quantity = move.product_uom_qty
            move.picked = True
        picking.with_context(skip_backorder=True).button_validate()
        return picking

    def _process_stock_movements_on_validate(self):
        """Génère de façon idempotente la sortie de consommation et le retour éventuel."""
        if not self.env.is_superuser() and not self.env.user.has_group('upt_core.group_upt_manager'):
            raise AccessError(_("Seul le responsable Maintenance & SAV peut déclencher les mouvements de stock."))
        consumption_loc = self.env.ref('upt_stock.stock_location_intervention_consumption')
        for inter in self:
            warehouse = inter._get_source_warehouse()
            stock_loc = warehouse.lot_stock_id

            part_lines = inter.line_ids.filtered(lambda l: l.line_type == 'part' and l.product_id.is_storable)
            if part_lines and not inter.picking_id:
                inter._check_parts_availability(stock_loc)
                # sudo() justifié : le responsable SAV déclenche la sortie stock lors de la validation
                # sans détenir nécessairement les droits d'administration d'inventaire complets.
                picking = inter.sudo()._create_and_validate_picking(
                    part_lines, stock_loc, consumption_loc, warehouse, inter.name
                )
                inter.sudo().write({'picking_id': picking.id})

            return_lines = inter.line_ids.filtered(lambda l: l.line_type == 'return' and l.product_id.is_storable)
            if return_lines and not inter.return_picking_id:
                reasons = '; '.join(return_lines.mapped('return_reason'))
                # sudo() justifié : retour de pièce défectueuse tracé automatiquement à la validation.
                ret_picking = inter.sudo()._create_and_validate_picking(
                    return_lines, consumption_loc, stock_loc, warehouse, f"{inter.name} (Retour)"
                )
                inter.sudo().write({'return_picking_id': ret_picking.id})
                inter.message_post(
                    body=_("Retour en stock enregistré (%s) — Motif : %s", ret_picking.name, reasons),
                )

    def action_validate(self):
        # Vérifier la disponibilité avant validation de l'état
        for inter in self:
            if inter.line_ids.filtered(lambda l: l.line_type == 'part' and l.product_id.is_storable):
                # sudo() justifié : accès lecture à l'entrepôt société pour le contrôle stock.
                warehouse = inter.sudo()._get_source_warehouse()
                inter._check_parts_availability(warehouse.lot_stock_id)
        res = super().action_validate()
        self._process_stock_movements_on_validate()
        return res

    def _get_default_tva_20(self):
        self.ensure_one()
        tax = self.env['account.tax'].search([
            ('type_tax_use', '=', 'sale'),
            ('amount', '=', 20.0),
            ('amount_type', '=', 'percent'),
            ('company_id', 'in', [self.company_id.id, False]),
        ], limit=1)
        if not tax:
            tax = self.env.ref('upt_stock.upt_tax_tva_20', raise_if_not_found=False)
        return tax

    def _is_billable(self):
        self.ensure_one()
        return not self.ticket_id or self.ticket_id.coverage == 'billable'

    def action_create_sale_order(self):
        """Crée un devis brouillon (TVA 20 %) pour une intervention facturable (AC-07)."""
        is_authorized = (
            self.env.is_superuser()
            or self.env.user.has_group('upt_core.group_upt_sales_user')
            or self.env.user.has_group('upt_core.group_upt_manager')
        )
        if not is_authorized:
            raise AccessError(
                _("Seuls les commerciaux et responsables SAV peuvent générer un devis.")
            )

        for inter in self:
            if not inter._is_billable():
                raise UserError(
                    _("Impossible de créer un devis : l'intervention est couverte (%s) (AC-07).", inter.ticket_id.coverage)
                )
            if inter.sale_order_id:
                raise UserError(
                    _("Un devis (%s) existe déjà pour cette intervention.", inter.sale_order_id.name)
                )
            billable_lines = inter.line_ids.filtered(lambda l: l.line_type in ('service', 'part'))
            if not billable_lines:
                raise UserError(
                    _("Ajoutez au moins une prestation ou pièce consommée avant de créer un devis.")
                )

            tva_20 = inter._get_default_tva_20()
            order_lines = []
            for line in billable_lines:
                line_vals = {
                    'name': line.name,
                    'product_uom_qty': line.quantity,
                    'price_unit': line.unit_price,
                }
                if line.product_id:
                    line_vals['product_id'] = line.product_id.id
                if tva_20:
                    line_vals['tax_id'] = [(6, 0, [tva_20.id])]
                order_lines.append((0, 0, line_vals))

            # sudo() justifié : création de sale.order brouillon et liaison sur upt.intervention
            # après vérification explicite du rôle commercial / responsable.
            order = inter.env['sale.order'].sudo().create({
                'partner_id': inter.client_id.id,
                'origin': inter.name,
                'company_id': inter.company_id.id,
                'order_line': order_lines,
            })
            inter.sudo().write({'sale_order_id': order.id})
        return {
            'type': 'ir.actions.act_window',
            'name': _('Devis client'),
            'res_model': 'sale.order',
            'view_mode': 'form',
            'res_id': self[:1].sale_order_id.id,
        }
