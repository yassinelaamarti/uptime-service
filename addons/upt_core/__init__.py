from . import models


def _post_init_hook(env):
    """Attribue une référence interne unique aux équipements existants avant l'installation."""
    seq_model = env['ir.sequence']
    equipments = env['maintenance.equipment'].with_context(active_test=False).search([
        '|', ('code', '=', False), ('code', '=', 'Nouveau'),
    ])
    for equipment in equipments:
        equipment.code = seq_model.next_by_code('upt.equipment.code')
