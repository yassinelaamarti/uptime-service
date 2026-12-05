{
    'name': 'Uptime Service - Interventions Terrain',
    'version': '18.0.0.3.0',
    'category': 'Services/Field Service',
    'summary': 'Interventions techniques, planning calendrier, workflow validé et bon d\'intervention PDF',
    'description': """
Uptime Service - Module Interventions Terrain (upt_field_service)
=================================================================
Gestion des interventions techniques correctives et préventives :
- Interventions numérotées par séquence (INT/YYYY/XXXX) liées au ticket et à l'équipement
- Types configurables (Diagnostic, Réparation, Installation, Préventive, Corrective, Contrôle technique)
- Workflow en 5 étapes (Planifiée -> Affectée -> En cours -> Terminée -> Validée)
- Validation réservée au responsable avec diagnostic et travaux réalisés obligatoires
- Blocage de résolution du ticket tant qu'une intervention liée n'est pas validée
- Vue calendrier par technicien, mentions légales Maroc (ICE, RC, IF) et bon d'intervention PDF QWeb
    """,
    'author': 'Yassine Laamarti',
    'license': 'LGPL-3',
    'depends': [
        'upt_core',
        'upt_helpdesk',
    ],
    'data': [
        'security/ir.model.access.csv',
        'security/upt_field_service_rules.xml',
        'data/ir_sequence_data.xml',
        'data/upt_intervention_type_data.xml',
        'report/upt_intervention_report.xml',
        'views/res_company_views.xml',
        'views/upt_intervention_type_views.xml',
        'views/upt_intervention_views.xml',
        'views/upt_ticket_views.xml',
        'views/upt_field_service_menus.xml',
    ],
    'demo': [
        'demo/upt_field_service_demo.xml',
    ],
    'installable': True,
    'application': False,
    'auto_install': False,
}
