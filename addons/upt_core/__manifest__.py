{
    'name': 'Uptime Service - Noyau Équipements',
    'version': '18.0.0.1.1',
    'category': 'Services/Maintenance',
    'summary': 'Gestion des équipements clients HVAC et industriels, garanties et sécurité',
    'description': """
Uptime Service - Module noyau (upt_core)
========================================
Extension par héritage de maintenance.equipment pour la gestion des équipements clients :
- Référence interne unique générée par séquence (ir.sequence)
- Client propriétaire, site d'installation, marque, modèle, numéro de série unique
- Cycle de vie (Brouillon, Actif, En maintenance, Hors service, Retiré)
- Compteur d'heures de fonctionnement
- Gestion des garanties (dates, statut calculé stocké, vérification à une date donnée, alerte planifiée)
- Groupes de sécurité Uptime Service, ACL et règles d'accès
    """,
    'author': 'Yassine Laamarti',
    'license': 'LGPL-3',
    'depends': [
        'base',
        'contacts',
        'mail',
        'maintenance',
    ],
    'data': [
        'security/upt_security.xml',
        'security/ir.model.access.csv',
        'data/ir_sequence_data.xml',
        'data/equipment_category_data.xml',
        'data/ir_cron_data.xml',
        'views/maintenance_equipment_views.xml',
    ],
    'demo': [
        'demo/upt_demo_data.xml',
    ],
    'installable': True,
    'application': True,
    'auto_install': False,
    'post_init_hook': '_post_init_hook',
}
