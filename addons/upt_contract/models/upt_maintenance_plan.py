from datetime import datetime, time, timedelta
from dateutil.relativedelta import relativedelta

from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError


class UptMaintenancePlan(models.Model):
    """Plan de maintenance préventive générant des échéances périodiques."""

    _name = 'upt.maintenance.plan'
    _description = 'Plan de maintenance préventive'
    _order = 'id desc'

    name = fields.Char(
        string='Nom du plan',
        required=True,
    )
    contract_id = fields.Many2one(
        comodel_name='upt.contract',
        string='Contrat',
        required=True,
        ondelete='cascade',
        index=True,
    )
    intervention_type_id = fields.Many2one(
        comodel_name='upt.intervention.type',
        string="Type d'intervention",
        required=True,
        default=lambda self: self.env.ref('upt_field_service.intervention_type_preventive', raise_if_not_found=False),
    )
    technician_id = fields.Many2one(
        comodel_name='res.users',
        string='Technicien attitré',
        domain=lambda self: [('groups_id', 'in', [self.env.ref('upt_core.group_upt_technician').id])],
    )
    lead_days = fields.Integer(
        string='Anticipation (jours)',
        default=7,
        required=True,
        help="Nombre de jours avant la date d'échéance à partir duquel le cron génère l'intervention.",
    )
    schedule_ids = fields.One2many(
        comodel_name='upt.maintenance.schedule',
        inverse_name='plan_id',
        string='Échéances préventives',
    )

    @api.constrains('lead_days')
    def _check_lead_days(self):
        for plan in self:
            if plan.lead_days < 0:
                raise ValidationError(_("Le délai d'anticipation ne peut pas être négatif."))

    @api.constrains('technician_id')
    def _check_technician_group(self):
        for plan in self:
            if plan.technician_id and not plan.technician_id.has_group('upt_core.group_upt_technician'):
                raise ValidationError(
                    _("Le technicien attitré doit appartenir au groupe Technicien Uptime.")
                )

    def action_generate_schedules(self):
        """Génère les échéances manquantes du plan sans doublon selon la fréquence du contrat."""
        Schedule = self.env['upt.maintenance.schedule']
        for plan in self:
            contract = plan.contract_id
            if not contract.line_ids:
                raise UserError(_("Ajoutez au moins un équipement couvert au contrat avant de planifier."))
            months_step = contract._get_frequency_months()
            existing = {
                (s.equipment_id.id, s.due_date)
                for s in Schedule.search([('contract_id', '=', contract.id)])
            }
            to_create = []
            current_date = contract.date_start
            while current_date <= contract.date_end:
                for line in contract.line_ids:
                    key = (line.equipment_id.id, current_date)
                    if key not in existing:
                        existing.add(key)
                        to_create.append({
                            'plan_id': plan.id,
                            'equipment_id': line.equipment_id.id,
                            'due_date': current_date,
                        })
                current_date = current_date + relativedelta(months=months_step)
            if to_create:
                Schedule.create(to_create)
        return True


class UptMaintenanceSchedule(models.Model):
    """Échéance préventive unique par (contrat, équipement, date) (AC-09)."""

    _name = 'upt.maintenance.schedule'
    _description = 'Échéance préventive'
    _order = 'due_date asc, id asc'

    plan_id = fields.Many2one(
        comodel_name='upt.maintenance.plan',
        string='Plan préventif',
        required=True,
        ondelete='cascade',
        index=True,
    )
    contract_id = fields.Many2one(
        comodel_name='upt.contract',
        string='Contrat',
        related='plan_id.contract_id',
        store=True,
        readonly=True,
        index=True,
    )
    equipment_id = fields.Many2one(
        comodel_name='maintenance.equipment',
        string='Équipement',
        required=True,
        index=True,
    )
    due_date = fields.Date(
        string="Date d'échéance",
        required=True,
        index=True,
    )
    intervention_id = fields.Many2one(
        comodel_name='upt.intervention',
        string='Intervention générée',
        readonly=True,
        copy=False,
    )
    state = fields.Selection(
        selection=[
            ('pending', 'À générer'),
            ('generated', 'Générée'),
            ('cancelled', 'Annulée'),
        ],
        string='État',
        default='pending',
        required=True,
        copy=False,
    )

    _sql_constraints = [
        (
            'contract_equipment_due_unique',
            'unique(contract_id, equipment_id, due_date)',
            "Une seule échéance préventive est autorisée par contrat, équipement et date (AC-09) !",
        ),
    ]

    @api.model
    def _cron_generate_preventive_interventions(self, reference_date=None):
        """Génère les interventions préventives éligibles de manière strictement idempotente (AC-09)."""
        ref_date = reference_date or fields.Date.context_today(self)
        pending_schedules = self.search([
            ('state', '=', 'pending'),
            ('intervention_id', '=', False),
            ('contract_id.state', '=', 'active'),
        ])
        Intervention = self.env['upt.intervention']

        for schedule in pending_schedules:
            contract = schedule.contract_id
            plan = schedule.plan_id
            if not (contract.date_start <= schedule.due_date <= contract.date_end):
                continue
            limit_date = ref_date + timedelta(days=plan.lead_days)
            if schedule.due_date > limit_date:
                continue

            # Double garde anti-doublon si une intervention équivalente existe déjà pour ce créneau
            planned_dt = datetime.combine(schedule.due_date, time(9, 0, 0))
            already = self.search_count([
                ('contract_id', '=', contract.id),
                ('equipment_id', '=', schedule.equipment_id.id),
                ('due_date', '=', schedule.due_date),
                ('intervention_id', '!=', False),
            ])
            if already:
                continue

            inter_vals = {
                'client_id': contract.client_id.id,
                'equipment_id': schedule.equipment_id.id,
                'intervention_type_id': plan.intervention_type_id.id,
                'planned_date': planned_dt,
                'location': schedule.equipment_id.location or (
                    schedule.equipment_id.site_id.display_name if schedule.equipment_id.site_id else False
                ),
            }
            if plan.technician_id:
                inter_vals['technician_id'] = plan.technician_id.id

            intervention = Intervention.create(inter_vals)
            if plan.technician_id:
                intervention.action_assign()
            schedule.write({
                'intervention_id': intervention.id,
                'state': 'generated',
            })
        return True
