from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


class UptInterventionLine(models.Model):
    """Ligne de prestation d'une intervention (les pièces stock sont ajoutées par upt_stock)."""

    _name = 'upt.intervention.line'
    _description = "Ligne d'intervention"
    _order = 'id'

    intervention_id = fields.Many2one(
        comodel_name='upt.intervention',
        string='Intervention',
        required=True,
        ondelete='cascade',
        index=True,
    )
    name = fields.Char(
        string='Description',
        required=True,
    )
    quantity = fields.Float(
        string='Quantité',
        default=1.0,
        required=True,
    )
    unit_price = fields.Float(
        string='Prix / Coût unitaire',
        default=0.0,
    )
    subtotal = fields.Float(
        string='Sous-total',
        compute='_compute_subtotal',
        store=True,
    )
    currency_id = fields.Many2one(
        comodel_name='res.currency',
        related='intervention_id.currency_id',
        store=False,
    )

    @api.depends('quantity', 'unit_price')
    def _compute_subtotal(self):
        for line in self:
            line.subtotal = line.quantity * line.unit_price

    @api.constrains('quantity', 'unit_price')
    def _check_positive_values(self):
        for line in self:
            if line.quantity <= 0:
                raise ValidationError(_("La quantité d'une ligne d'intervention doit être strictement positive."))
            if line.unit_price < 0:
                raise ValidationError(_("Le prix unitaire ne peut pas être négatif."))
