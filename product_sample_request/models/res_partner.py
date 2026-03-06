from odoo import api, fields, models


class ResPartner(models.Model):
    _inherit = 'res.partner'

    sample_request_ids = fields.One2many('product.sample.request', 'partner_id', string='Solicitudes de Muestra')
    sample_count = fields.Integer(string='Nº Muestras', compute='_compute_sample_count', store=True)

    @api.depends('sample_request_ids')
    def _compute_sample_count(self):
        """
        Calcula el número total de solicitudes de muestra del cliente.

        Propósito: Proveer el contador que alimenta el stat button en la
        vista formulario del cliente, mostrando cuántas solicitudes de
        muestra tiene asociadas en cualquier estado.

        Comportamiento: Utiliza read_group para un cómputo eficiente sin
        cargar todos los registros en memoria. Asigna 0 si el partner no
        tiene solicitudes asociadas.

        Args:
            self: Conjunto de registros res.partner a procesar.

        Returns:
            None. Asigna el valor directamente al campo sample_count.
        """
        sample_data = self.env['product.sample.request']._read_group(
            domain=[('partner_id', 'in', self.ids)],
            fields=['partner_id'],
            groupby=['partner_id'],
        )
        mapped_data = {group['partner_id'][0]: group['partner_id_count'] for group in sample_data}
        for partner in self:
            partner.sample_count = mapped_data.get(partner.id, 0)

    def action_view_sample_requests(self):
        """
        Abre la vista lista/formulario de solicitudes de muestra filtradas por cliente.

        Propósito: Navegar desde la ficha del cliente directamente a sus
        solicitudes de muestra, usando el stat button del formulario.

        Comportamiento: Retorna una acción de ventana que aplica el dominio
        del cliente actual. Si solo hay un registro, abre el formulario
        directamente; si hay varios, abre la vista lista.

        Args:
            self: Registro único de res.partner. Se asume ensure_one().

        Returns:
            dict: Acción de tipo 'ir.actions.act_window' con dominio filtrado.
        """
        self.ensure_one()
        action = {
            'type': 'ir.actions.act_window',
            'name': 'Solicitudes de Muestra',
            'res_model': 'product.sample.request',
            'view_mode': 'tree,form,kanban',
            'domain': [('partner_id', '=', self.id)],
            'context': {
                'default_partner_id': self.id,
            },
        }
        if self.sample_count == 1:
            action['view_mode'] = 'form'
            action['res_id'] = self.sample_request_ids[0].id
        return action
