{
    'name': 'Uptime Service - Helpdesk & SLA',
    'version': '18.0.0.2.0',
    'category': 'Services/Helpdesk',
    'summary': 'Gestion des tickets SAV et pannes, workflow contrôlé, priorités, SLA ouvrés et notifications',
    'description': """
Uptime Service - Module Helpdesk & SLA (upt_helpdesk)
=====================================================
Gestion des demandes d'intervention et réclamations SAV :
- Tickets numérotés par séquence (TCK/YYYY/XXXX) liés au client et à l'équipement
- Workflow en 8 étapes avec transitions contrôlées par méthodes métier
- Types de tickets configurables dont réclamations SAV (AC-12)
- Couverture automatique (Garantie / Facturable) évaluée à la date de déclaration (AC-11)
- Politiques SLA avec double échéance (prise en charge et résolution) sur calendrier ouvré
- Alertes et escalade SLA idempotentes via action planifiée (15 min)
- Chatter, notifications internes et sécurité par groupes
    """,
    'author': 'Yassine Laamarti',
    'license': 'LGPL-3',
    'depends': [
        'upt_core',
        'mail',
        'resource',
    ],
    'data': [
        'security/ir.model.access.csv',
        'security/upt_helpdesk_rules.xml',
        'data/ir_sequence_data.xml',
        'data/upt_ticket_stage_data.xml',
        'data/upt_ticket_type_data.xml',
        'data/upt_sla_policy_data.xml',
        'data/ir_cron_sla.xml',
        'views/upt_ticket_stage_views.xml',
        'views/upt_ticket_type_views.xml',
        'views/upt_sla_policy_views.xml',
        'views/upt_ticket_views.xml',
        'views/maintenance_equipment_views.xml',
        'views/upt_helpdesk_menus.xml',
    ],
    'demo': [
        'demo/upt_helpdesk_demo.xml',
    ],
    'installable': True,
    'application': False,
    'auto_install': False,
}
