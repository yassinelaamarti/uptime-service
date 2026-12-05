from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


class UptSlaPolicy(models.Model):
    """Politique SLA définissant les cibles par priorité et le calendrier ouvré."""

    _name = 'upt.sla.policy'
    _description = 'Politique SLA'
    _order = 'is_default desc, name, id'

    name = fields.Char(
        string='Nom de la politique',
        required=True,
    )
    active = fields.Boolean(
        string='Actif',
        default=True,
    )
    is_default = fields.Boolean(
        string='Politique par défaut',
        default=False,
        help="Appliquée automatiquement aux nouveaux tickets si aucune politique n'est précisée.",
    )
    calendar_id = fields.Many2one(
        comodel_name='resource.calendar',
        string='Calendrier ouvré',
        help="Laisser vide pour utiliser le calendrier standard de la société.",
    )
    at_risk_threshold = fields.Integer(
        string='Seuil à risque (%)',
        default=80,
        required=True,
        help="Pourcentage du délai consommé au-delà duquel le ticket est marqué À risque (ex. 80 %).",
    )
    company_id = fields.Many2one(
        comodel_name='res.company',
        string='Société',
        default=lambda self: self.env.company,
    )
    line_ids = fields.One2many(
        comodel_name='upt.sla.line',
        inverse_name='policy_id',
        string='Règles par priorité',
        copy=True,
    )

    @api.constrains('at_risk_threshold')
    def _check_at_risk_threshold(self):
        for policy in self:
            if not (1 <= policy.at_risk_threshold < 100):
                raise ValidationError(
                    _("Le seuil « à risque » doit être compris entre 1 % et 99 %.")
                )

    @api.constrains('is_default', 'active', 'company_id')
    def _check_single_default(self):
        for policy in self:
            if policy.is_default and policy.active:
                other = self.search([
                    ('id', '!=', policy.id),
                    ('is_default', '=', True),
                    ('active', '=', True),
                    ('company_id', 'in', [policy.company_id.id, False]),
                ], limit=1)
                if other:
                    raise ValidationError(
                        _("Une seule politique SLA active peut être marquée par défaut (%s).", other.name)
                    )

    def _get_effective_calendar(self, company=None):
        """Retourne le calendrier configuré sur la politique ou celui de la société."""
        self.ensure_one()
        target_company = company or self.company_id or self.env.company
        return self.calendar_id or target_company.resource_calendar_id

    def _get_line_for_priority(self, priority):
        """Retourne la ligne SLA correspondant à la priorité donnée."""
        self.ensure_one()
        return self.line_ids.filtered(lambda l: l.priority == priority)[:1]


class UptSlaLine(models.Model):
    """Délais SLA cibles pour une priorité donnée."""

    _name = 'upt.sla.line'
    _description = 'Ligne de politique SLA'
    _order = 'priority desc, id'

    policy_id = fields.Many2one(
        comodel_name='upt.sla.policy',
        string='Politique SLA',
        required=True,
        ondelete='cascade',
    )
    priority = fields.Selection(
        selection=[
            ('0', 'Basse'),
            ('1', 'Normale'),
            ('2', 'Haute'),
            ('3', 'Critique'),
        ],
        string='Priorité',
        required=True,
    )
    response_hours = fields.Float(
        string='Prise en charge cible (h)',
        required=True,
    )
    resolution_hours = fields.Float(
        string='Résolution cible (h)',
        required=True,
    )

    _sql_constraints = [
        (
            'policy_priority_unique',
            'unique(policy_id, priority)',
            "Une seule ligne SLA est autorisée par priorité et par politique !",
        ),
    ]

    @api.constrains('response_hours', 'resolution_hours')
    def _check_hours(self):
        for line in self:
            if line.response_hours <= 0 or line.resolution_hours <= 0:
                raise ValidationError(_("Les délais SLA doivent être strictement positifs."))
            if line.resolution_hours < line.response_hours:
                raise ValidationError(
                    _("Le délai de résolution doit être supérieur ou égal au délai de prise en charge.")
                )
