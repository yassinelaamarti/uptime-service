from datetime import timedelta

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, ValidationError


class MaintenanceEquipment(models.Model):
    """Extension par héritage de maintenance.equipment pour Uptime Service."""

    _inherit = 'maintenance.equipment'

    # --- Identification & constructeur ---
    code = fields.Char(
        string='Référence interne',
        copy=False,
        readonly=True,
        index=True,
        help="Référence interne unique générée automatiquement.",
    )
    brand = fields.Char(
        string='Marque',
        tracking=True,
    )

    # --- Client & localisation ---
    client_id = fields.Many2one(
        comodel_name='res.partner',
        string='Client propriétaire',
        tracking=True,
        index=True,
        check_company=True,
        help="Client propriétaire de l'équipement (distinct du fournisseur natif).",
    )
    site_id = fields.Many2one(
        comodel_name='res.partner',
        string="Site d'installation",
        domain="['|', ('id', '=', client_id), ('parent_id', '=', client_id)]",
        tracking=True,
        check_company=True,
        help="Adresse ou site du client où l'équipement est installé (ou le client lui-même).",
    )

    # --- Dates du cycle de vie ---
    purchase_date = fields.Date(
        string="Date d'achat",
        tracking=True,
    )
    installation_date = fields.Date(
        string="Date d'installation",
        tracking=True,
    )
    commissioning_date = fields.Date(
        string='Date de mise en service',
        tracking=True,
    )

    # --- Garantie (réutilise warranty_date natif comme date de fin) ---
    warranty_start_date = fields.Date(
        string='Début de garantie',
        tracking=True,
    )
    warranty_date = fields.Date(
        string='Fin de garantie',
        tracking=True,
    )
    warranty_status = fields.Selection(
        selection=[
            ('none', 'Sans garantie'),
            ('valid', 'Valide'),
            ('expired', 'Expirée'),
        ],
        string='Statut garantie',
        compute='_compute_warranty_status',
        store=True,
        index=True,
    )
    warranty_alert_sent = fields.Boolean(
        string='Alerte expiration envoyée',
        default=False,
        copy=False,
    )

    # --- Compteur & état ---
    operating_hours = fields.Float(
        string="Compteur d'heures",
        default=0.0,
        tracking=True,
        help="Heures de fonctionnement cumulées (groupes électrogènes, compresseurs, etc.).",
    )
    state = fields.Selection(
        selection=[
            ('draft', 'Brouillon'),
            ('active', 'Actif'),
            ('under_maintenance', 'En maintenance'),
            ('out_of_service', 'Hors service'),
            ('retired', 'Retiré'),
        ],
        string='État',
        default='draft',
        required=True,
        tracking=True,
        index=True,
    )

    # Redéfinition de la contrainte 'serial_no' avec le même nom pour remplacer celle du natif
    _sql_constraints = [
        (
            'code_unique',
            'unique(code)',
            "La référence interne de l'équipement doit être unique !",
        ),
        (
            'serial_no',
            'unique(serial_no)',
            "Un autre équipement existe déjà avec ce numéro de série !",
        ),
    ]

    # ------------------------------------------------------------------
    # Helpers internes
    # ------------------------------------------------------------------
    @api.model
    def _normalize_serial_no(self, vals):
        """Convertit un numéro de série vide ou composé d'espaces en False."""
        if 'serial_no' in vals:
            raw_serial = vals['serial_no']
            if isinstance(raw_serial, str):
                cleaned = raw_serial.strip()
                vals['serial_no'] = cleaned if cleaned else False
            elif not raw_serial:
                vals['serial_no'] = False

    def _get_warranty_status_at(self, check_date=None):
        """Retourne le statut de garantie ('none', 'valid', 'expired') à une date donnée."""
        self.ensure_one()
        if not self.warranty_date:
            return 'none'
        ref_date = check_date or fields.Date.context_today(self)
        if self.warranty_start_date and ref_date < self.warranty_start_date:
            return 'none'
        if ref_date <= self.warranty_date:
            return 'valid'
        return 'expired'

    # ------------------------------------------------------------------
    # Calculs & Onchange
    # ------------------------------------------------------------------
    @api.depends('warranty_start_date', 'warranty_date')
    def _compute_warranty_status(self):
        today = fields.Date.context_today(self)
        for equipment in self:
            equipment.warranty_status = equipment._get_warranty_status_at(today)

    @api.onchange('client_id')
    def _onchange_client_id(self):
        """Réinitialise le site si le client change."""
        if (
            self.site_id
            and self.site_id != self.client_id
            and self.site_id.parent_id != self.client_id
        ):
            self.site_id = False

    # ------------------------------------------------------------------
    # Contraintes métier
    # ------------------------------------------------------------------
    @api.constrains('site_id', 'client_id')
    def _check_site_client_coherence(self):
        for equipment in self:
            if not equipment.site_id:
                continue
            if not equipment.client_id:
                raise ValidationError(
                    _("Veuillez renseigner le client propriétaire avant de définir un site d'installation.")
                )
            if (
                equipment.site_id != equipment.client_id
                and equipment.site_id.parent_id != equipment.client_id
            ):
                raise ValidationError(
                    _(
                        "Le site « %(site)s » n'appartient pas au client « %(client)s ».",
                        site=equipment.site_id.display_name,
                        client=equipment.client_id.display_name,
                    )
                )
    @api.constrains('warranty_start_date', 'warranty_date')
    def _check_warranty_dates(self):
        for equipment in self:
            if (
                equipment.warranty_start_date
                and equipment.warranty_date
                and equipment.warranty_start_date > equipment.warranty_date
            ):
                raise ValidationError(
                    _("La date de début de garantie ne peut pas être postérieure à la date de fin de garantie.")
                )

    @api.constrains('purchase_date', 'installation_date', 'commissioning_date')
    def _check_lifecycle_dates(self):
        for equipment in self:
            if (
                equipment.purchase_date
                and equipment.installation_date
                and equipment.purchase_date > equipment.installation_date
            ):
                raise ValidationError(
                    _("La date d'achat ne peut pas être postérieure à la date d'installation.")
                )
            if (
                equipment.installation_date
                and equipment.commissioning_date
                and equipment.installation_date > equipment.commissioning_date
            ):
                raise ValidationError(
                    _("La date d'installation ne peut pas être postérieure à la date de mise en service.")
                )
            if (
                equipment.purchase_date
                and equipment.commissioning_date
                and equipment.purchase_date > equipment.commissioning_date
            ):
                raise ValidationError(
                    _("La date d'achat ne peut pas être postérieure à la date de mise en service.")
                )

    @api.constrains('operating_hours')
    def _check_operating_hours(self):
        for equipment in self:
            if equipment.operating_hours < 0:
                raise ValidationError(
                    _("Le compteur d'heures de fonctionnement ne peut pas être négatif.")
                )

    # ------------------------------------------------------------------
    # CRUD
    # ------------------------------------------------------------------
    @api.model_create_multi
    def create(self, vals_list):
        seq_model = self.env['ir.sequence']
        for vals in vals_list:
            self._normalize_serial_no(vals)
            if not vals.get('code') or vals.get('code') == 'Nouveau':
                vals['code'] = seq_model.next_by_code('upt.equipment.code')
        return super().create(vals_list)

    def write(self, vals):
        vals = dict(vals)
        self._normalize_serial_no(vals)
        if 'warranty_date' in vals and 'warranty_alert_sent' not in vals:
            vals['warranty_alert_sent'] = False
        return super().write(vals)

    # ------------------------------------------------------------------
    # Méthodes métier & transitions d'état
    # ------------------------------------------------------------------
    def is_warranty_valid_at(self, check_date=None):
        """Vérifie si la garantie de l'équipement est valide à une date donnée."""
        self.ensure_one()
        return self._get_warranty_status_at(check_date) == 'valid'

    def action_activate(self):
        self.write({'state': 'active'})

    def action_set_under_maintenance(self):
        self.write({'state': 'under_maintenance'})

    def action_set_out_of_service(self):
        self.write({'state': 'out_of_service'})

    def action_retire(self):
        if not self.env.is_superuser() and not self.env.user.has_group('upt_core.group_upt_manager'):
            raise AccessError(_("Seul le responsable Maintenance & SAV peut retirer un équipement."))
        self.write({'state': 'retired'})

    def action_set_draft(self):
        if not self.env.is_superuser() and not self.env.user.has_group('upt_core.group_upt_manager'):
            raise AccessError(_("Seul le responsable Maintenance & SAV peut remettre un équipement en brouillon."))
        self.write({'state': 'draft'})

    # ------------------------------------------------------------------
    # Action planifiée (Cron)
    # ------------------------------------------------------------------
    @api.model
    def _cron_check_warranty_expiration(self, days_before=30, reference_date=None):
        """Met à jour le statut de garantie stocké et alerte avant expiration (idempotent)."""
        ref_date = reference_date or fields.Date.context_today(self)

        # 1. Rafraîchir warranty_status pour tous les équipements ayant une date de fin
        equipments_with_warranty = self.search([('warranty_date', '!=', False)])
        for equipment in equipments_with_warranty:
            new_status = equipment._get_warranty_status_at(ref_date)
            if equipment.warranty_status != new_status:
                equipment.warranty_status = new_status

        # 2. Alerter pour les garanties expirant dans les `days_before` jours (une seule fois)
        limit_date = ref_date + timedelta(days=days_before)
        expiring_equipments = self.search([
            ('active', '=', True),
            ('state', '!=', 'retired'),
            ('warranty_alert_sent', '=', False),
            ('warranty_date', '>=', ref_date),
            ('warranty_date', '<=', limit_date),
        ])
        for equipment in expiring_equipments:
            responsible = (
                equipment.technician_user_id
                or equipment.category_id.technician_user_id
                or self.env.user
            )
            equipment.activity_schedule(
                'mail.mail_activity_data_todo',
                date_deadline=equipment.warranty_date,
                summary=_("Expiration prochaine de garantie : %s", equipment.display_name),
                note=_(
                    "La garantie de l'équipement %(name)s (réf. %(code)s) expire le %(date)s.",
                    name=equipment.name,
                    code=equipment.code,
                    date=equipment.warranty_date,
                ),
                user_id=responsible.id,
            )
            equipment.warranty_alert_sent = True
        return True
