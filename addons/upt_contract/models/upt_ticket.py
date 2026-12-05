from odoo import _, api, fields, models
from odoo.exceptions import AccessError


class UptTicket(models.Model):
    """Extension de la couverture des tickets avec les contrats actifs et décompte de quota."""

    _inherit = 'upt.ticket'

    contract_id = fields.Many2one(
        comodel_name='upt.contract',
        string='Contrat appliqué',
        compute='_compute_coverage',
        store=True,
        readonly=False,
        tracking=True,
    )

    @api.model
    def _selection_coverage(self):
        return super()._selection_coverage() + [('contract', 'Contrat')]

    def _find_eligible_contract(self):
        """Retourne un contrat actif couvrant l'équipement à date_declared avec quota disponible."""
        self.ensure_one()
        if not self.equipment_id or not self.date_declared:
            return self.env['upt.contract']
        declared_date = fields.Datetime.context_timestamp(self, self.date_declared).date()
        # sudo() justifié : la vérification de couverture consulte les contrats actifs et leur quota
        # quel que soit le groupe de l'utilisateur créant/modifiant le ticket.
        candidates = self.env['upt.contract'].sudo().search([
            ('state', '=', 'active'),
            ('coverage_type', '=', 'preventive_corrective'),
            ('date_start', '<=', declared_date),
            ('date_end', '>=', declared_date),
            ('line_ids.equipment_id', '=', self.equipment_id.id),
        ], order='date_start asc, id asc')
        for contract in candidates:
            used = self.env['upt.ticket'].sudo().search_count([
                ('contract_id', '=', contract.id),
                ('coverage', '=', 'contract'),
                ('id', '!=', self.id),
            ])
            if used < contract.included_interventions:
                return contract
        return self.env['upt.contract']

    @api.depends('equipment_id', 'date_declared')
    def _compute_coverage(self):
        for ticket in self:
            contract = ticket._find_eligible_contract()
            if contract:
                ticket.contract_id = contract
                ticket.coverage = 'contract'
            else:
                ticket.contract_id = False
                ticket.coverage = ticket._get_coverage_value()

    def write(self, vals):
        is_mgr_or_su = self.env.is_superuser() or self.env.user.has_group('upt_core.group_upt_manager')
        if 'contract_id' in vals and not is_mgr_or_su:
            raise AccessError(
                _("Seul le responsable Maintenance & SAV peut modifier manuellement le contrat appliqué.")
            )
        return super().write(vals)
