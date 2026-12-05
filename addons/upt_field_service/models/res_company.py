from odoo import fields, models


class ResCompany(models.Model):
    """Ajout des mentions légales Maroc manquantes (RC, IF) ; ICE réutilise company_registry."""

    _inherit = 'res.company'

    upt_rc = fields.Char(
        string='RC (Registre de Commerce)',
        help="Numéro au Registre de Commerce affiché sur les bons d'intervention.",
    )
    upt_if = fields.Char(
        string='IF (Identifiant Fiscal)',
        help="Identifiant Fiscal Maroc affiché sur les bons d'intervention.",
    )
