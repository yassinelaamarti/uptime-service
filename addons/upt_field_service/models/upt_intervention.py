from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError


class UptIntervention(models.Model):
    """Intervention technique terrain ou atelier liée à un équipement et éventuellement à un ticket."""

    _name = 'upt.intervention'
    _description = 'Intervention technique'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'planned_date desc, id desc'

    name = fields.Char(
        string='Numéro',
        required=True,
        copy=False,
        readonly=True,
        default='Nouveau',
        index=True,
    )
    ticket_id = fields.Many2one(
        comodel_name='upt.ticket',
        string='Ticket associé',
        tracking=True,
        index=True,
        check_company=True,
    )
    client_id = fields.Many2one(
        comodel_name='res.partner',
        string='Client',
        required=True,
        tracking=True,
        index=True,
        check_company=True,
    )
    equipment_id = fields.Many2one(
        comodel_name='maintenance.equipment',
        string='Équipement',
        required=True,
        tracking=True,
        index=True,
        check_company=True,
    )
    technician_id = fields.Many2one(
        comodel_name='res.users',
        string='Technicien',
        domain=lambda self: [('groups_id', 'in', [self.env.ref('upt_core.group_upt_technician').id])],
        tracking=True,
        index=True,
    )
    intervention_type_id = fields.Many2one(
        comodel_name='upt.intervention.type',
        string="Type d'intervention",
        required=True,
        tracking=True,
    )
    planned_date = fields.Datetime(
        string='Date planifiée',
        default=fields.Datetime.now,
        tracking=True,
        index=True,
    )
    date_start = fields.Datetime(
        string='Début',
        tracking=True,
    )
    date_end = fields.Datetime(
        string='Fin',
        tracking=True,
    )
    duration_hours = fields.Float(
        string='Temps passé (h)',
        compute='_compute_duration_hours',
        store=True,
        readonly=False,
        tracking=True,
    )
    location = fields.Char(
        string='Lieu',
        tracking=True,
    )
    diagnostic = fields.Text(
        string='Diagnostic',
        tracking=True,
    )
    work_done = fields.Text(
        string='Travaux réalisés',
        tracking=True,
    )
    line_ids = fields.One2many(
        comodel_name='upt.intervention.line',
        inverse_name='intervention_id',
        string='Prestations',
    )
    total_cost = fields.Float(
        string='Coût total',
        compute='_compute_total_cost',
        store=True,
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
    validated_by_id = fields.Many2one(
        comodel_name='res.users',
        string='Validée par',
        readonly=True,
        copy=False,
        tracking=True,
    )
    validated_date = fields.Datetime(
        string='Date de validation',
        readonly=True,
        copy=False,
    )
    state = fields.Selection(
        selection=[
            ('planned', 'Planifiée'),
            ('assigned', 'Affectée'),
            ('in_progress', 'En cours'),
            ('completed', 'Terminée'),
            ('validated', 'Validée'),
        ],
        string='État',
        default='planned',
        required=True,
        copy=False,
        tracking=True,
        index=True,
    )

    _sql_constraints = [
        (
            'name_unique',
            'unique(name)',
            "Le numéro de l'intervention doit être unique !",
        ),
    ]

    # ------------------------------------------------------------------
    # Calculs & Onchange
    # ------------------------------------------------------------------
    @api.depends('date_start', 'date_end')
    def _compute_duration_hours(self):
        for inter in self:
            if inter.date_start and inter.date_end and inter.date_end >= inter.date_start:
                inter.duration_hours = (inter.date_end - inter.date_start).total_seconds() / 3600.0
            elif not inter.duration_hours:
                inter.duration_hours = 0.0

    @api.depends('line_ids.subtotal')
    def _compute_total_cost(self):
        for inter in self:
            inter.total_cost = sum(inter.line_ids.mapped('subtotal'))

    @api.onchange('ticket_id')
    def _onchange_ticket_id(self):
        if self.ticket_id:
            self.client_id = self.ticket_id.client_id
            if self.ticket_id.equipment_id:
                self.equipment_id = self.ticket_id.equipment_id
            if self.ticket_id.technician_id and not self.technician_id:
                self.technician_id = self.ticket_id.technician_id

    @api.onchange('equipment_id')
    def _onchange_equipment_id(self):
        if self.equipment_id:
            if self.equipment_id.client_id:
                self.client_id = self.equipment_id.client_id
            if not self.location:
                self.location = self.equipment_id.location or (
                    self.equipment_id.site_id.display_name if self.equipment_id.site_id else False
                )

    # ------------------------------------------------------------------
    # Contraintes serveur
    # ------------------------------------------------------------------
    @api.constrains('date_start', 'date_end')
    def _check_dates(self):
        for inter in self:
            if inter.date_start and inter.date_end and inter.date_end < inter.date_start:
                raise ValidationError(
                    _("La date de fin d'intervention ne peut pas être antérieure à la date de début.")
                )

    @api.constrains('duration_hours')
    def _check_duration_hours(self):
        for inter in self:
            if inter.duration_hours < 0:
                raise ValidationError(_("Le temps passé ne peut pas être négatif."))

    @api.constrains('ticket_id', 'client_id', 'equipment_id')
    def _check_ticket_equipment_client_coherence(self):
        for inter in self:
            if inter.ticket_id:
                if inter.client_id != inter.ticket_id.client_id:
                    raise ValidationError(
                        _("Le client de l'intervention doit correspondre à celui du ticket associé.")
                    )
                if inter.ticket_id.equipment_id and inter.equipment_id != inter.ticket_id.equipment_id:
                    raise ValidationError(
                        _("L'équipement de l'intervention doit correspondre à celui du ticket associé.")
                    )
            if inter.equipment_id and inter.equipment_id.client_id and inter.client_id != inter.equipment_id.client_id:
                raise ValidationError(
                    _("Le client de l'intervention doit correspondre au client propriétaire de l'équipement.")
                )

    @api.constrains('technician_id')
    def _check_technician_group(self):
        for inter in self:
            if inter.technician_id and not inter.technician_id.has_group('upt_core.group_upt_technician'):
                raise ValidationError(
                    _(
                        "L'utilisateur « %s » n'appartient pas au groupe Technicien Uptime (AC-04).",
                        inter.technician_id.name,
                    )
                )

    # ------------------------------------------------------------------
    # CRUD
    # ------------------------------------------------------------------
    @api.model_create_multi
    def create(self, vals_list):
        seq_model = self.env['ir.sequence']
        for vals in vals_list:
            if not vals.get('name') or vals.get('name') == 'Nouveau':
                vals['name'] = seq_model.next_by_code('upt.intervention.code')
            if vals.get('ticket_id') and not vals.get('client_id'):
                ticket = self.env['upt.ticket'].browse(vals['ticket_id'])
                vals['client_id'] = ticket.client_id.id
                if ticket.equipment_id and not vals.get('equipment_id'):
                    vals['equipment_id'] = ticket.equipment_id.id
        return super().create(vals_list)

    def write(self, vals):
        if (
            'state' in vals
            and not self.env.context.get('upt_allow_state_change')
            and not self.env.context.get('install_mode')
        ):
            raise UserError(
                _("Les transitions d'état d'une intervention doivent passer par les boutons d'action.")
            )
        return super().write(vals)

    # ------------------------------------------------------------------
    # Workflow contrôlé : Planned -> Assigned -> In Progress -> Completed -> Validated
    # ------------------------------------------------------------------
    def _transition_state(self, target_state, allowed_from, extra_vals=None):
        for inter in self:
            if inter.state not in allowed_from:
                raise UserError(
                    _(
                        "Transition non autorisée depuis l'état « %(current)s » vers « %(target)s ».",
                        current=inter.state,
                        target=target_state,
                    )
                )
        vals = {'state': target_state}
        if extra_vals:
            vals.update(extra_vals)
        return self.with_context(upt_allow_state_change=True).write(vals)

    def action_assign(self):
        if not self.env.is_superuser() and not self.env.user.has_group('upt_core.group_upt_manager'):
            raise AccessError(
                _("Seul le responsable Maintenance & SAV peut affecter une intervention.")
            )
        for inter in self:
            if not inter.technician_id:
                raise UserError(_("Veuillez sélectionner un technicien avant d'affecter l'intervention."))
        return self._transition_state('assigned', {'planned'})

    def action_start(self):
        now = fields.Datetime.now()
        for inter in self:
            extra = {} if inter.date_start else {'date_start': now}
            inter._transition_state('in_progress', {'assigned'}, extra)
        return True

    def action_complete(self):
        now = fields.Datetime.now()
        for inter in self:
            extra = {} if inter.date_end else {'date_end': now}
            inter._transition_state('completed', {'in_progress'}, extra)
        return True

    def action_validate(self):
        if not self.env.is_superuser() and not self.env.user.has_group('upt_core.group_upt_manager'):
            raise AccessError(
                _("Seul le responsable Maintenance & SAV peut valider une intervention.")
            )
        for inter in self:
            if not inter.diagnostic or not inter.diagnostic.strip():
                raise UserError(_("Veuillez renseigner le diagnostic avant de valider l'intervention."))
            if not inter.work_done or not inter.work_done.strip():
                raise UserError(_("Veuillez renseigner les travaux réalisés avant de valider l'intervention."))
        return self._transition_state(
            'validated',
            {'completed'},
            {
                'validated_by_id': self.env.user.id,
                'validated_date': fields.Datetime.now(),
            },
        )
