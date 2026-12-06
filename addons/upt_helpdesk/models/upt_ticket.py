from datetime import timedelta

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError


class UptTicket(models.Model):
    """Ticket SAV ou demande d'intervention avec workflow contrôlé et SLA ouvré."""

    _name = 'upt.ticket'
    _description = 'Ticket SAV / Intervention'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'priority desc, date_declared desc, id desc'

    # ------------------------------------------------------------------
    # Valeurs par défaut & expand
    # ------------------------------------------------------------------
    @api.model
    def _default_stage_id(self):
        return self.env.ref('upt_helpdesk.stage_new', raise_if_not_found=False)

    @api.model
    def _default_sla_policy_id(self):
        return self.env['upt.sla.policy'].search([
            ('is_default', '=', True),
            ('active', '=', True),
            ('company_id', 'in', [self.env.company.id, False]),
        ], limit=1)

    @api.model
    def _read_group_stage_ids(self, stages, domain):
        return stages.search([], order=stages._order)

    # ------------------------------------------------------------------
    # Champs
    # ------------------------------------------------------------------
    name = fields.Char(
        string='Référence',
        required=True,
        copy=False,
        readonly=True,
        default='Nouveau',
        index=True,
    )
    subject = fields.Char(
        string='Objet',
        required=True,
        tracking=True,
    )
    description = fields.Text(
        string='Description',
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
        tracking=True,
        index=True,
        check_company=True,
    )
    date_declared = fields.Datetime(
        string='Date de déclaration',
        required=True,
        default=fields.Datetime.now,
        tracking=True,
        index=True,
    )
    ticket_type_id = fields.Many2one(
        comodel_name='upt.ticket.type',
        string='Type de ticket',
        required=True,
        tracking=True,
    )
    is_complaint = fields.Boolean(
        string='Réclamation SAV',
        related='ticket_type_id.is_complaint',
        store=False,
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
        default='1',
        tracking=True,
        index=True,
    )
    responsible_id = fields.Many2one(
        comodel_name='res.users',
        string='Responsable',
        required=True,
        default=lambda self: self.env.user,
        tracking=True,
    )
    technician_id = fields.Many2one(
        comodel_name='res.users',
        string='Technicien',
        domain=lambda self: [('groups_id', 'in', [self.env.ref('upt_core.group_upt_technician').id])],
        tracking=True,
        index=True,
    )
    stage_id = fields.Many2one(
        comodel_name='upt.ticket.stage',
        string='Étape',
        required=True,
        default=_default_stage_id,
        group_expand='_read_group_stage_ids',
        copy=False,
        tracking=True,
        index=True,
    )
    stage_code = fields.Char(
        string='Code étape',
        related='stage_id.code',
        store=True,
        index=True,
    )
    company_id = fields.Many2one(
        comodel_name='res.company',
        string='Société',
        required=True,
        default=lambda self: self.env.company,
    )

    # --- Couverture (AC-11 : calculée à la date de déclaration, stockée, modifiable par le manager) ---
    coverage = fields.Selection(
        selection='_selection_coverage',
        string='Couverture',
        compute='_compute_coverage',
        store=True,
        readonly=False,
        tracking=True,
    )

    # --- SLA ---
    sla_policy_id = fields.Many2one(
        comodel_name='upt.sla.policy',
        string='Politique SLA',
        default=_default_sla_policy_id,
        tracking=True,
    )
    sla_response_deadline = fields.Datetime(
        string='Échéance prise en charge',
        copy=False,
        readonly=True,
        tracking=True,
        index=True,
    )
    sla_resolution_deadline = fields.Datetime(
        string='Échéance résolution',
        copy=False,
        readonly=True,
        tracking=True,
        index=True,
    )
    response_date = fields.Datetime(
        string='Date de prise en charge',
        copy=False,
        readonly=True,
        tracking=True,
    )
    resolution_date = fields.Datetime(
        string='Date de résolution',
        copy=False,
        readonly=True,
        tracking=True,
    )
    close_date = fields.Datetime(
        string='Date de clôture',
        copy=False,
        readonly=True,
        tracking=True,
    )
    sla_status = fields.Selection(
        selection=[
            ('ok', 'Dans les délais'),
            ('at_risk', 'À risque'),
            ('late', 'En retard'),
            ('met', 'SLA respecté'),
            ('breached', 'SLA non respecté'),
        ],
        string='Statut SLA',
        compute='_compute_sla_status',
        search='_search_sla_status',
        store=False,
    )
    at_risk_notified = fields.Boolean(
        string='Alerte à risque envoyée',
        default=False,
        copy=False,
    )
    late_notified = fields.Boolean(
        string='Alerte retard envoyée',
        default=False,
        copy=False,
    )

    # --- Résolution, réclamation SAV & satisfaction ---
    resolution = fields.Text(
        string='Résolution',
        tracking=True,
    )
    complaint_decision = fields.Selection(
        selection=[
            ('repair', 'Réparation'),
            ('replacement', 'Remplacement'),
            ('refusal', 'Refus motivé'),
        ],
        string='Décision SAV',
        tracking=True,
    )
    complaint_reason = fields.Text(
        string='Motif de réclamation',
    )
    satisfaction_rating = fields.Integer(
        string='Note de satisfaction (1-5)',
        tracking=True,
        help="Note de satisfaction client de 1 à 5 saisie à la clôture.",
    )
    reopen_reason = fields.Text(
        string='Motif de réouverture',
        tracking=True,
    )
    is_upt_manager = fields.Boolean(
        compute='_compute_is_upt_manager',
        store=False,
    )

    def _compute_is_upt_manager(self):
        is_mgr = self.env.user.has_group('upt_core.group_upt_manager')
        for ticket in self:
            ticket.is_upt_manager = is_mgr

    _sql_constraints = [
        (
            'name_unique',
            'unique(name)',
            "La référence du ticket doit être unique !",
        ),
    ]

    # ------------------------------------------------------------------
    # Points d'extension et helpers
    # ------------------------------------------------------------------
    @api.model
    def _selection_coverage(self):
        """Point d'extension pour ajouter 'contract' dans upt_contract."""
        return [
            ('warranty', 'Garantie'),
            ('billable', 'Facturable'),
        ]

    def _get_coverage_value(self):
        """Détermine la couverture à la date de déclaration (extensible dans upt_contract)."""
        self.ensure_one()
        if self.equipment_id and self.date_declared:
            declared_date = fields.Datetime.context_timestamp(self, self.date_declared).date()
            if self.equipment_id.is_warranty_valid_at(declared_date):
                return 'warranty'
        return 'billable'

    @api.depends('equipment_id', 'date_declared')
    def _compute_coverage(self):
        for ticket in self:
            ticket.coverage = ticket._get_coverage_value()

    @api.onchange('equipment_id')
    def _onchange_equipment_id(self):
        if self.equipment_id and self.equipment_id.client_id:
            self.client_id = self.equipment_id.client_id

    def _compute_sla_deadlines_vals(self, policy, priority, date_declared, company):
        """Calcule les deux échéances SLA en UTC naïf via resource.calendar.plan_hours."""
        if not policy or not date_declared:
            return {
                'sla_response_deadline': False,
                'sla_resolution_deadline': False,
                'at_risk_notified': False,
                'late_notified': False,
            }
        line = policy._get_line_for_priority(priority)
        if not line:
            return {
                'sla_response_deadline': False,
                'sla_resolution_deadline': False,
                'at_risk_notified': False,
                'late_notified': False,
            }
        calendar = policy._get_effective_calendar(company)
        if calendar:
            # plan_hours attend un datetime UTC naïf (make_aware le localise en UTC
            # et revert le reconvertit en UTC naïf après calcul dans le fuseau du calendrier).
            resp_dt = calendar.plan_hours(line.response_hours, date_declared, compute_leaves=True)
            res_dt = calendar.plan_hours(line.resolution_hours, date_declared, compute_leaves=True)
        else:
            resp_dt = False
            res_dt = False
        if not resp_dt:
            resp_dt = date_declared + timedelta(hours=line.response_hours)
        if not res_dt:
            res_dt = date_declared + timedelta(hours=line.resolution_hours)
        return {
            'sla_response_deadline': resp_dt,
            'sla_resolution_deadline': res_dt,
            'at_risk_notified': False,
            'late_notified': False,
        }

    def _get_sla_status_at(self, ref_dt=None):
        """Évalue le statut SLA à l'instant donné en s'appuyant sur response_date et resolution_date."""
        self.ensure_one()
        if not self.sla_response_deadline and not self.sla_resolution_deadline:
            return False

        # Ticket déjà résolu (ou clôturé) : mesure du respect sur response_date et resolution_date
        if self.resolution_date:
            resp_ok = (
                not self.sla_response_deadline
                or (self.response_date and self.response_date <= self.sla_response_deadline)
            )
            res_ok = (
                not self.sla_resolution_deadline
                or self.resolution_date <= self.sla_resolution_deadline
            )
            return 'met' if (resp_ok and res_ok) else 'breached'

        if self.stage_id.is_closed:
            # Clôture éventuelle sans resolution_date (fallback défensif)
            return 'breached'

        now = ref_dt or fields.Datetime.now()
        # Échéance active : prise en charge tant que response_date n'est pas posée, sinon résolution
        active_deadline = (
            self.sla_response_deadline
            if (not self.response_date and self.sla_response_deadline)
            else self.sla_resolution_deadline
        )
        if not active_deadline:
            return False

        if now > active_deadline or (self.sla_resolution_deadline and now > self.sla_resolution_deadline):
            return 'late'

        threshold = (self.sla_policy_id.at_risk_threshold if self.sla_policy_id else 80) or 80
        start_dt = self.date_declared or now
        total_seconds = (active_deadline - start_dt).total_seconds()
        if total_seconds > 0:
            # Ratio temps écoulé sur [date_declared, échéance] pour éviter des calculs calendrier coûteux à l'affichage
            elapsed_seconds = (now - start_dt).total_seconds()
            if elapsed_seconds >= total_seconds * (threshold / 100.0):
                return 'at_risk'
        return 'ok'

    @api.depends(
        'sla_response_deadline',
        'sla_resolution_deadline',
        'response_date',
        'resolution_date',
        'date_declared',
        'stage_id',
        'sla_policy_id.at_risk_threshold',
    )
    def _compute_sla_status(self):
        now = fields.Datetime.now()
        for ticket in self:
            ticket.sla_status = ticket._get_sla_status_at(now)

    def _search_sla_status(self, operator, value):
        """Permet de filtrer sur sla_status (champ non stocké) tout en respectant les Record Rules."""
        all_statuses = {'ok', 'at_risk', 'late', 'met', 'breached', False}
        if operator in ('=', 'in'):
            targets = {value} if operator == '=' else set(value)
        elif operator in ('!=', 'not in'):
            excluded = {value} if operator == '!=' else set(value)
            targets = all_statuses - excluded
        else:
            raise UserError(_("Opérateur de recherche non supporté pour le statut SLA : %s", operator))

        open_only = targets <= {'ok', 'at_risk', 'late'}
        domain = ['|', ('sla_response_deadline', '!=', False), ('sla_resolution_deadline', '!=', False)]
        if open_only:
            domain = [('resolution_date', '=', False), ('stage_id.is_closed', '=', False)] + domain
        candidates = self.search(domain) if not (False in targets) else self.search([])
        now = fields.Datetime.now()
        matching_ids = [t.id for t in candidates if t._get_sla_status_at(now) in targets]
        return [('id', 'in', matching_ids)]

    # ------------------------------------------------------------------
    # Contraintes serveur
    # ------------------------------------------------------------------
    @api.constrains('client_id', 'equipment_id')
    def _check_client_equipment_coherence(self):
        for ticket in self:
            if (
                ticket.equipment_id
                and ticket.equipment_id.client_id
                and ticket.client_id != ticket.equipment_id.client_id
            ):
                raise ValidationError(
                    _(
                        "Le client du ticket (« %(ticket_client)s ») doit correspondre au client propriétaire de l'équipement (« %(eq_client)s »).",
                        ticket_client=ticket.client_id.display_name,
                        eq_client=ticket.equipment_id.client_id.display_name,
                    )
                )

    @api.constrains('technician_id')
    def _check_technician_group(self):
        for ticket in self:
            if ticket.technician_id and not ticket.technician_id.has_group('upt_core.group_upt_technician'):
                raise ValidationError(
                    _(
                        "L'utilisateur « %s » n'appartient pas au groupe Technicien Uptime (AC-04).",
                        ticket.technician_id.name,
                    )
                )

    @api.constrains('satisfaction_rating')
    def _check_satisfaction_rating(self):
        for ticket in self:
            if ticket.satisfaction_rating and not (1 <= ticket.satisfaction_rating <= 5):
                raise ValidationError(
                    _("La note de satisfaction doit être comprise entre 1 et 5.")
                )

    # ------------------------------------------------------------------
    # Notifications internes
    # ------------------------------------------------------------------
    def _notify_responsible_on_create(self):
        for ticket in self:
            if ticket.responsible_id and ticket.responsible_id.partner_id:
                ticket.message_subscribe(partner_ids=[ticket.responsible_id.partner_id.id])
                ticket.message_post(
                    body=_("Nouveau ticket créé : %s", ticket.name),
                    partner_ids=[ticket.responsible_id.partner_id.id],
                    subtype_xmlid='mail.mt_comment',
                )

    def _notify_technician_assigned(self):
        for ticket in self:
            if ticket.technician_id and ticket.technician_id.partner_id:
                ticket.message_subscribe(partner_ids=[ticket.technician_id.partner_id.id])
                ticket.message_post(
                    body=_("Vous avez été affecté au ticket %s.", ticket.name),
                    partner_ids=[ticket.technician_id.partner_id.id],
                    subtype_xmlid='mail.mt_comment',
                )

    # ------------------------------------------------------------------
    # CRUD
    # ------------------------------------------------------------------
    @api.model_create_multi
    def create(self, vals_list):
        seq_model = self.env['ir.sequence']
        default_policy = self._default_sla_policy_id()
        for vals in vals_list:
            if not vals.get('name') or vals.get('name') == 'Nouveau':
                vals['name'] = seq_model.next_by_code('upt.ticket.code')
            if not vals.get('date_declared'):
                vals['date_declared'] = fields.Datetime.now()
            if 'sla_policy_id' not in vals and default_policy:
                vals['sla_policy_id'] = default_policy.id

            policy = (
                self.env['upt.sla.policy'].browse(vals['sla_policy_id'])
                if vals.get('sla_policy_id')
                else self.env['upt.sla.policy']
            )
            company = (
                self.env['res.company'].browse(vals['company_id'])
                if vals.get('company_id')
                else self.env.company
            )
            priority = vals.get('priority', '1')
            date_decl = fields.Datetime.to_datetime(vals['date_declared'])
            vals.update(self._compute_sla_deadlines_vals(policy, priority, date_decl, company))

        tickets = super().create(vals_list)
        tickets._notify_responsible_on_create()
        tickets.filtered('technician_id')._notify_technician_assigned()
        return tickets

    def write(self, vals):
        vals = dict(vals)
        # Protection des transitions d'étape hors méthodes d'action
        if (
            'stage_id' in vals
            and not self.env.context.get('upt_allow_stage_change')
            and not self.env.context.get('install_mode')
        ):
            raise UserError(
                _("Les changements d'étape doivent passer par les boutons d'action du workflow.")
            )

        # Contrôle rôle manager pour la couverture (AC-11) et la politique SLA
        is_mgr_or_su = self.env.is_superuser() or self.env.user.has_group('upt_core.group_upt_manager')
        if 'coverage' in vals and not self.env.context.get('upt_bypass_coverage_check') and not is_mgr_or_su:
            raise AccessError(
                _("Seul le responsable Maintenance & SAV peut modifier manuellement la couverture (AC-11).")
            )
        if 'sla_policy_id' in vals and not is_mgr_or_su:
            raise AccessError(
                _("Seul le responsable Maintenance & SAV peut modifier la politique SLA d'un ticket.")
            )

        prev_techs = {t.id: t.technician_id.id for t in self} if 'technician_id' in vals else {}

        res = super().write(vals)

        # Recalcul SLA si priorité, politique ou date de déclaration modifiée
        if any(k in vals for k in ('priority', 'sla_policy_id', 'date_declared')):
            for ticket in self:
                if not ticket.stage_id.is_closed:
                    sla_vals = ticket._compute_sla_deadlines_vals(
                        ticket.sla_policy_id,
                        ticket.priority,
                        ticket.date_declared,
                        ticket.company_id,
                    )
                    super(UptTicket, ticket).write(sla_vals)

        if 'technician_id' in vals and vals['technician_id']:
            changed = self.filtered(lambda t: prev_techs.get(t.id) != t.technician_id.id)
            changed._notify_technician_assigned()

        return res

    # ------------------------------------------------------------------
    # Transitions de workflow contrôlées
    # ------------------------------------------------------------------
    def _transition_to(self, target_xmlid, allowed_from_codes, extra_vals=None):
        """Applique une transition d'étape contrôlée via une clé de contexte dédiée."""
        target_stage = self.env.ref(target_xmlid)
        for ticket in self:
            if ticket.stage_id.code not in allowed_from_codes:
                raise UserError(
                    _(
                        "Transition non autorisée depuis l'étape « %(current)s » vers « %(target)s ».",
                        current=ticket.stage_id.name,
                        target=target_stage.name,
                    )
                )
        vals = {'stage_id': target_stage.id}
        if extra_vals:
            vals.update(extra_vals)
        return self.with_context(upt_allow_stage_change=True).write(vals)

    def _check_manager_role(self, action_label):
        if not self.env.is_superuser() and not self.env.user.has_group('upt_core.group_upt_manager'):
            raise AccessError(
                _("Seul le responsable Maintenance & SAV est autorisé à %s.", action_label)
            )

    def action_qualify(self):
        self._check_manager_role(_("qualifier un ticket"))
        return self._transition_to('upt_helpdesk.stage_qualified', {'new'})

    def action_assign(self):
        self._check_manager_role(_("affecter un ticket"))
        for ticket in self:
            if not ticket.technician_id:
                raise UserError(_("Veuillez affecter un technicien avant de valider l'affectation."))
        now = fields.Datetime.now()
        for ticket in self:
            extra = {} if ticket.response_date else {'response_date': now}
            ticket._transition_to('upt_helpdesk.stage_assigned', {'qualified'}, extra)
        return True

    def action_start(self):
        return self._transition_to(
            'upt_helpdesk.stage_in_progress',
            {'assigned', 'waiting_customer', 'waiting_parts'},
        )

    def action_wait_customer(self):
        return self._transition_to('upt_helpdesk.stage_waiting_customer', {'in_progress'})

    def action_wait_parts(self):
        return self._transition_to('upt_helpdesk.stage_waiting_parts', {'in_progress'})

    def action_resolve(self):
        now = fields.Datetime.now()
        return self._transition_to(
            'upt_helpdesk.stage_resolved',
            {'in_progress', 'waiting_customer', 'waiting_parts'},
            {'resolution_date': now},
        )

    def action_reopen(self):
        for ticket in self:
            if not ticket.reopen_reason or not ticket.reopen_reason.strip():
                raise UserError(_("Veuillez renseigner le motif de réouverture avant de réouvrir le ticket."))
        self._transition_to(
            'upt_helpdesk.stage_in_progress',
            {'resolved'},
            {'resolution_date': False},
        )
        for ticket in self:
            ticket.message_post(
                body=_("Ticket réouvert. Motif : %s", ticket.reopen_reason),
                subtype_xmlid='mail.mt_comment',
            )
        return True

    def action_close(self):
        self._check_manager_role(_("clôturer un ticket"))
        for ticket in self:
            if not ticket.resolution or not ticket.resolution.strip():
                raise UserError(_("Impossible de clôturer le ticket sans résolution renseignée."))
            if ticket.ticket_type_id.is_complaint and not ticket.complaint_decision:
                raise UserError(
                    _("Impossible de clôturer une réclamation SAV sans décision renseignée (AC-12).")
                )
        now = fields.Datetime.now()
        return self._transition_to(
            'upt_helpdesk.stage_closed',
            {'resolved'},
            {'close_date': now},
        )

    # ------------------------------------------------------------------
    # Action planifiée SLA (15 min, idempotente)
    # ------------------------------------------------------------------
    @api.model
    def _cron_check_sla_deadlines(self, reference_dt=None):
        """Surveille les tickets ouverts et envoie des alertes SLA idempotentes."""
        now = reference_dt or fields.Datetime.now()
        open_tickets = self.search([
            ('stage_id.is_closed', '=', False),
            ('resolution_date', '=', False),
            '|',
            ('sla_response_deadline', '!=', False),
            ('sla_resolution_deadline', '!=', False),
        ])
        for ticket in open_tickets:
            status = ticket._get_sla_status_at(now)
            responsible = ticket.responsible_id or self.env.user
            if status == 'late' and not ticket.late_notified:
                ticket.activity_schedule(
                    'mail.mail_activity_data_todo',
                    date_deadline=fields.Date.context_today(ticket),
                    summary=_("SLA dépassé : %s", ticket.name),
                    note=_(
                        "Le ticket %(ref)s (%(subject)s) est en retard par rapport à son échéance SLA.",
                        ref=ticket.name,
                        subject=ticket.subject,
                    ),
                    user_id=responsible.id,
                )
                ticket.message_post(
                    body=_("Escalade SLA : le ticket %s a dépassé son échéance.", ticket.name),
                    partner_ids=[responsible.partner_id.id] if responsible.partner_id else [],
                    subtype_xmlid='mail.mt_comment',
                )
                ticket.write({'late_notified': True, 'at_risk_notified': True})
            elif status == 'at_risk' and not ticket.at_risk_notified:
                ticket.activity_schedule(
                    'mail.mail_activity_data_todo',
                    date_deadline=fields.Date.context_today(ticket),
                    summary=_("SLA à risque : %s", ticket.name),
                    note=_(
                        "Le ticket %(ref)s (%(subject)s) approche de son échéance SLA.",
                        ref=ticket.name,
                        subject=ticket.subject,
                    ),
                    user_id=responsible.id,
                )
                ticket.message_post(
                    body=_("Alerte SLA : le ticket %s approche de son échéance.", ticket.name),
                    partner_ids=[responsible.partner_id.id] if responsible.partner_id else [],
                    subtype_xmlid='mail.mt_comment',
                )
                ticket.write({'at_risk_notified': True})
        return True
