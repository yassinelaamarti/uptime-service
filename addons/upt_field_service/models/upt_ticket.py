from odoo import _, fields, models
from odoo.exceptions import UserError


class UptTicket(models.Model):
    """Lien entre tickets SAV et interventions terrain."""

    _inherit = 'upt.ticket'

    intervention_ids = fields.One2many(
        comodel_name='upt.intervention',
        inverse_name='ticket_id',
        string='Interventions',
    )
    intervention_count = fields.Integer(
        string="Nombre d'interventions",
        compute='_compute_intervention_count',
    )

    def _compute_intervention_count(self):
        grouped = self.env['upt.intervention']._read_group(
            domain=[('ticket_id', 'in', self.ids)],
            groupby=['ticket_id'],
            aggregates=['__count'],
        )
        counts = {ticket.id: count for ticket, count in grouped}
        for ticket in self:
            ticket.intervention_count = counts.get(ticket.id, 0)

    def action_view_interventions(self):
        """Ouvre les interventions liées au ticket."""
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Interventions - %s', self.name),
            'res_model': 'upt.intervention',
            'view_mode': 'list,calendar,form',
            'domain': [('ticket_id', '=', self.id)],
            'context': {
                'default_ticket_id': self.id,
                'default_client_id': self.client_id.id,
                'default_equipment_id': self.equipment_id.id,
                'default_technician_id': self.technician_id.id,
            },
        }

    def action_resolve(self):
        """Interdit la résolution si le ticket possède au moins une intervention non validée."""
        for ticket in self:
            unvalidated = ticket.intervention_ids.filtered(lambda i: i.state != 'validated')
            if unvalidated:
                raise UserError(
                    _(
                        "Impossible de résoudre le ticket %s : les interventions suivantes ne sont pas encore validées (%s).",
                        ticket.name,
                        ', '.join(unvalidated.mapped('name')),
                    )
                )
        return super().action_resolve()
