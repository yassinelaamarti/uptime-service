{
    'name': 'Uptime Service - Contrats & Préventif',
    'version': '18.0.0.4.0',
    'category': 'Services/Maintenance',
    'summary': 'Contrats de maintenance, quotas, plans préventifs et génération anti-doublons',
    'description': """
Uptime Service - Module Contrats & Maintenance Préventive (upt_contract)
========================================================================
Gestion des contrats clients et des visites préventives :
- Contrats numérotés (CTR/YYYY/XXXX) avec équipements couverts, dates, fréquence et quota
- Plans et échéances préventives avec contrainte SQL d'unicité (contrat, équipement, date)
- Cron de génération d'interventions préventives idempotent (AC-09)
- Extension de la couverture des tickets avec 'Contrat' et décompte automatique du quota
- Sécurité dédiée pour les commerciaux, responsables et techniciens
    """,
    'author': 'Yassine Laamarti',
    'license': 'LGPL-3',
    'depends': [
        'upt_field_service',
        'sale',
        'account',
    ],
    'data': [
        'security/ir.model.access.csv',
        'security/upt_contract_rules.xml',
        'data/ir_sequence_data.xml',
        'data/ir_cron_preventive.xml',
        'views/upt_contract_views.xml',
        'views/upt_maintenance_plan_views.xml',
        'views/upt_ticket_views.xml',
        'views/upt_contract_menus.xml',
    ],
    'demo': [
        'demo/upt_contract_demo.xml',
    ],
    'installable': True,
    'application': False,
    'auto_install': False,
}
