{
    'name': 'Uptime Service - Stock & Devis',
    'version': '18.0.0.4.0',
    'category': 'Services/Field Service',
    'summary': 'Consommation et retour de pièces sur stock natif, devis clients TVA 20%',
    'description': """
Uptime Service - Module Stock & Facturation SAV (upt_stock)
===========================================================
Liaison des interventions avec le stock et les ventes Odoo :
- Lignes de pièces consommées avec contrôle de quantité libre avant validation
- Sortie de stock idempotente à la validation vers « Consommation interventions »
- Retour de pièce défectueuse avec motif obligatoire via mouvement inverse
- Génération de devis client (sale.order, TVA 20 %) uniquement si facturable
- Configuration de règles de réapprovisionnement natives en démo
    """,
    'author': 'Yassine Laamarti',
    'license': 'LGPL-3',
    'depends': [
        'upt_field_service',
        'stock',
        'purchase',
        'sale',
    ],
    'data': [
        'security/upt_stock_security.xml',
        'data/stock_location_data.xml',
        'data/account_tax_data.xml',
        'views/upt_intervention_views.xml',
    ],
    'demo': [
        'demo/upt_stock_demo.xml',
    ],
    'installable': True,
    'application': False,
    'auto_install': False,
}
