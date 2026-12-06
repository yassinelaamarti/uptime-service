from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError


class UptContract(models.Model):
    """Contrat de maintenance client couvrant des équipements avec quota et fréquence."""

    _name = 'upt.contract'
    _description = 'Contrat de maintenance'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'date_start desc, id desc'

    name = fields.Char(
        string='Référence contrat',
        required=True,
        copy=False,
        readonly=True,
        default='Nouveau',
        index=True,
    )
    client_id = fields.Many2one(
        comodel_name='res.partner',
        string='Client',
        required=True,
        tracking=True,
        index=True,
        check_company=True,
    )
    date_start = fields.Date(
        string='Date de début',
        required=True,
        tracking=True,
    )
    date_end = fields.Date(
        string='Date de fin',
        required=True,
        tracking=True,
    )
    coverage_type = fields.Selection(
        selection=[
            ('preventive', 'Préventif seul'),
            ('preventive_corrective', 'Préventif et correctif'),
        ],
        string='Type de couverture',
        default='preventive_corrective',
        required=True,
        tracking=True,
    )
    included_interventions = fields.Integer(
        string='Interventions incluses (quota)',
        default=0,
        required=True,
        tracking=True,
    )
    used_interventions = fields.Integer(
        string='Interventions décomptées',
        compute='_compute_quota_usage',
        store=False,
    )
    remaining_interventions = fields.Integer(
        string='Quota restant',
        compute='_compute_quota_usage',
        store=False,
    )
    visit_frequency = fields.Selection(
        selection=[
            ('monthly', 'Mensuelle (1 mois)'),
            ('quarterly', 'Trimestrielle (3 mois)'),
            ('semiannual', 'Semestrielle (6 mois)'),
            ('annual', 'Annuelle (12 mois)'),
        ],
        string='Fréquence des visites',
        default='semiannual',
        required=True,
        tracking=True,
    )
    pricing_terms = fields.Text(
        string='Conditions tarifaires',
    )
    annual_amount = fields.Float(
        string='Montant annuel HT',
        default=0.0,
        tracking=True,
    )
    currency_id = fields.Many2one(
        comodel_name='res.currency',
        string='Devise',
        default=lambda self: self.env.company.currency_id,
    )
    company_id = fields.Many2one(
        comodel_name='res.company',
        string='Société',
        required=True,
        default=lambda self: self.env.company,
    )
    line_ids = fields.One2many(
        comodel_name='upt.contract.line',
        inverse_name='contract_id',
        string='Équipements couverts',
        copy=True,
    )
    plan_ids = fields.One2many(
        comodel_name='upt.maintenance.plan',
        inverse_name='contract_id',
        string='Plans préventifs',
    )
    ticket_ids = fields.One2many(
        comodel_name='upt.ticket',
        inverse_name='contract_id',
        string='Tickets couverts',
    )
    state = fields.Selection(
        selection=[
            ('draft', 'Brouillon'),
            ('active', 'Actif'),
            ('expired', 'Expiré'),
            ('cancelled', 'Annulé'),
        ],
        string='État',
        default='draft',
        required=True,
        copy=False,
        tracking=True,
        index=True,
    )

    _sql_constraints = [
        (
            'name_unique',
            'unique(name)',
            "La référence du contrat doit être unique !",
        ),
    ]

    def _compute_quota_usage(self):
        # sudo() justifié : décompte global du quota consommé sur upt.ticket
        # indépendamment des Record Rules technicien.
        grouped = self.env['upt.ticket'].sudo()._read_group(
            domain=[('contract_id', 'in', self.ids), ('coverage', '=', 'contract')],
            groupby=['contract_id'],
            aggregates=['__count'],
        )
        counts = {contract.id: count for contract, count in grouped}
        for contract in self:
            used = counts.get(contract.id, 0)
            contract.used_interventions = used
            contract.remaining_interventions = max(0, contract.included_interventions - used)

    @api.constrains('date_start', 'date_end')
    def _check_dates(self):
        for contract in self:
            if contract.date_start and contract.date_end and contract.date_end < contract.date_start:
                raise ValidationError(
                    _("La date de fin du contrat ne peut pas être antérieure à sa date de début.")
                )

    @api.constrains('included_interventions', 'annual_amount')
    def _check_non_negative(self):
        for contract in self:
            if contract.included_interventions < 0:
                raise ValidationError(_("Le quota d'interventions incluses ne peut pas être négatif."))
            if contract.annual_amount < 0:
                raise ValidationError(_("Le montant annuel ne peut pas être négatif."))

    @api.model_create_multi
    def create(self, vals_list):
        seq_model = self.env['ir.sequence']
        for vals in vals_list:
            if not vals.get('name') or vals.get('name') == 'Nouveau':
                vals['name'] = seq_model.next_by_code('upt.contract.code')
        return super().create(vals_list)

    def write(self, vals):
        if (
            'state' in vals
            and not self.env.context.get('upt_allow_state_change')
            and not self.env.context.get('install_mode')
        ):
            raise UserError(
                _("Les transitions d'état d'un contrat doivent passer par les boutons d'action.")
            )
        return super().write(vals)

    def _transition_state(self, target_state, allowed_from):
        for contract in self:
            if contract.state not in allowed_from:
                raise UserError(
                    _(
                        "Transition non autorisée depuis « %(current)s » vers « %(target)s ».",
                        current=contract.state,
                        target=target_state,
                    )
                )
        return self.with_context(upt_allow_state_change=True).write({'state': target_state})

    def action_activate(self):
        return self._transition_state('active', {'draft'})

    def action_expire(self):
        return self._transition_state('expired', {'active'})

    def action_cancel(self):
        return self._transition_state('cancelled', {'draft', 'active'})

    def _get_frequency_months(self):
        self.ensure_one()
        return {
            'monthly': 1,
            'quarterly': 3,
            'semiannual': 6,
            'annual': 12,
        }[self.visit_frequency]


class UptContractLine(models.Model):
    """Équipement couvert par un contrat de maintenance."""

    _name = 'upt.contract.line'
    _description = 'Ligne de contrat (équipement couvert)'
    _order = 'id'

    contract_id = fields.Many2one(
        comodel_name='upt.contract',
        string='Contrat',
        required=True,
        ondelete='cascade',
        index=True,
    )
    equipment_id = fields.Many2one(
        comodel_name='maintenance.equipment',
        string='Équipement',
        required=True,
        index=True,
    )
    notes = fields.Char(string='Remarques')

    _sql_constraints = [
        (
            'contract_equipment_unique',
            'unique(contract_id, equipment_id)',
            "Un équipement ne peut figurer qu'une seule fois dans le même contrat !",
        ),
    ]

    @api.constrains('contract_id', 'equipment_id')
    def _check_equipment_client(self):
        for line in self:
            if (
                line.equipment_id.client_id
                and line.contract_id.client_id
                and line.equipment_id.client_id != line.contract_id.client_id
            ):
                raise ValidationError(
                    _("L'équipement couvert doit appartenir au client du contrat.")
                )
