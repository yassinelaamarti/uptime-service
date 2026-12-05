from odoo import fields, models


class UptTicketType(models.Model):
    """Type configurable de ticket SAV / intervention."""

    _name = 'upt.ticket.type'
    _description = 'Type de ticket'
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
    is_complaint = fields.Boolean(
        string='Réclamation SAV',
        default=False,
        help="Si coché, une décision SAV est obligatoire avant la clôture du ticket (AC-12).",
    )
    active = fields.Boolean(
        string='Actif',
        default=True,
    )

    _sql_constraints = [
        (
            'code_unique',
            'unique(code)',
            "Le code d'un type de ticket doit être unique !",
        ),
    ]
