from odoo import fields, models


class UptInterventionType(models.Model):
    """Type configurable d'intervention technique."""

    _name = 'upt.intervention.type'
    _description = "Type d'intervention"
    _order = 'sequence, id'

    name = fields.Char(
        string='Libellé',
        required=True,
        translate=True,
    )
    code = fields.Char(
        string='Code',
        copy=False,
        index=True,
    )
    sequence = fields.Integer(
        string='Séquence',
        default=10,
    )
    active = fields.Boolean(
        string='Actif',
        default=True,
    )

    _sql_constraints = [
        (
            'code_unique',
            'unique(code)',
            "Le code d'un type d'intervention doit être unique !",
        ),
    ]
