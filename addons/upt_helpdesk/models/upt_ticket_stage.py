from odoo import fields, models


class UptTicketStage(models.Model):
    """Étape configurable du cycle de vie d'un ticket SAV."""

    _name = 'upt.ticket.stage'
    _description = 'Étape de ticket'
    _order = 'sequence, id'

    name = fields.Char(
        string='Libellé',
        required=True,
        translate=True,
    )
    code = fields.Char(
        string='Clé technique',
        required=True,
        copy=False,
        index=True,
        help="Identifiant technique utilisé par les méthodes de transition (ex. new, qualified, resolved).",
    )
    sequence = fields.Integer(
        string='Séquence',
        default=10,
    )
    fold = fields.Boolean(
        string='Repliée en Kanban',
        default=False,
    )
    is_closed = fields.Boolean(
        string='Étape de clôture',
        default=False,
        help="Indique que le ticket est clôturé et que l'horloge SLA est arrêtée.",
    )
    description = fields.Text(string='Description')

    _sql_constraints = [
        (
            'code_unique',
            'unique(code)',
            "La clé technique d'une étape de ticket doit être unique !",
        ),
    ]
