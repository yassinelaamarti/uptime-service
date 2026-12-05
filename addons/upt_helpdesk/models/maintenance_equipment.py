from odoo import _, fields, models


class MaintenanceEquipment(models.Model):
    """Ajout du suivi des tickets SAV sur la fiche équipement."""

    _inherit = 'maintenance.equipment'

    ticket_ids = fields.One2many(
        comodel_name='upt.ticket',
        inverse_name='equipment_id',
        string='Tickets SAV',
    )
    ticket_count = fields.Integer(
        string='Nombre de tickets',
        compute='_compute_ticket_count',
    )

    def _compute_ticket_count(self):
        grouped = self.env['upt.ticket']._read_group(
            domain=[('equipment_id', 'in', self.ids)],
            groupby=['equipment_id'],
            aggregates=['__count'],
        )
        counts = {equipment.id: count for equipment, count in grouped}
        for equipment in self:
            equipment.ticket_count = counts.get(equipment.id, 0)

    def action_view_tickets(self):
        """Ouvre la liste des tickets associés à cet équipement."""
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Tickets - %s', self.display_name),
            'res_model': 'upt.ticket',
            'view_mode': 'list,kanban,form',
            'domain': [('equipment_id', '=', self.id)],
            'context': {
                'default_equipment_id': self.id,
                'default_client_id': self.client_id.id,
            },
        }
