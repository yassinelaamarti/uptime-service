from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


class UptInterventionLine(models.Model):
    """Extension des lignes d'intervention avec gestion des pièces et retours stock."""

    _inherit = 'upt.intervention.line'

    company_id = fields.Many2one(
        comodel_name='res.company',
        related='intervention_id.company_id',
        store=True,
    )
    line_type = fields.Selection(
        selection=[
            ('service', 'Prestation'),
            ('part', 'Pièce consommée'),
            ('return', 'Retour pièce défectueuse'),
        ],
        string='Type de ligne',
        default='service',
        required=True,
    )
    product_id = fields.Many2one(
        comodel_name='product.product',
        string='Produit / Pièce',
        check_company=True,
    )
    free_qty = fields.Float(
        string='Quantité libre',
        compute='_compute_free_qty',
        # compute_sudo=True justifié : lecture informative du stock libre sans imposer
        # les droits complets stock.group_stock_user aux commerciaux ou techniciens.
        compute_sudo=True,
    )
    return_reason = fields.Text(
        string='Motif de retour',
        help="Obligatoire pour les lignes de retour de pièce défectueuse.",
    )

    @api.depends('product_id')
    def _compute_free_qty(self):
        for line in self:
            line.free_qty = line.product_id.free_qty if line.product_id else 0.0

    @api.onchange('product_id', 'line_type')
    def _onchange_product_id(self):
        if self.product_id:
            if not self.name:
                self.name = self.product_id.display_name
            if self.line_type == 'return':
                self.unit_price = 0.0
            elif not self.unit_price:
                self.unit_price = self.product_id.lst_price

    @api.constrains('line_type', 'product_id', 'return_reason')
    def _check_part_and_return_fields(self):
        for line in self:
            if line.line_type in ('part', 'return') and not line.product_id:
                raise ValidationError(
                    _("Veuillez sélectionner un produit pour une ligne de type pièce ou retour.")
                )
            if line.line_type == 'return' and (not line.return_reason or not line.return_reason.strip()):
                raise ValidationError(
                    _("Un motif de retour est obligatoire pour toute pièce défectueuse retournée en stock.")
                )
