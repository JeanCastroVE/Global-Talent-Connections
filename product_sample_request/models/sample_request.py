from odoo import api, fields, models, _
from odoo.exceptions import UserError, ValidationError

ls_state = [('draft', 'Borrador'),
            ('confirmed', 'Confirmado'),
            ('sent', 'Enviado'),
            ('received', 'Recibido'),
            ('rejected', 'Rechazado'),
            ('cancelled', 'Cancelado')]


def _is_stock_installed(env):
    """
    Determina si el módulo stock está instalado en la base de datos actual.

    Args:
        env: Entorno Odoo usado para consultar el estado del módulo.

    Returns:
        bool: ``True`` si el módulo ``stock`` está instalado, ``False`` en caso contrario.
    """
    return bool(env['ir.module.module'].sudo().search_count([
        ('name', '=', 'stock'),
        ('state', '=', 'installed'),
    ]))


class ProductSampleRequest(models.Model):
    _name = 'product.sample.request'
    _description = 'Solicitud de Muestra de Producto'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'request_date desc, name desc'

    name = fields.Char(string='Referencia', required=True, copy=False, readonly=True, default=lambda self: _('Nuevo'), tracking=True)
    partner_id = fields.Many2one('res.partner', string='Cliente', required=True, tracking=True, index=True)
    product_id = fields.Many2one('product.product', string='Producto', required=True, tracking=True, index=True)
    quantity = fields.Float(string='Cantidad', required=True, default=1.0, tracking=True)
    request_date = fields.Date(string='Fecha de Solicitud', required=True, default=fields.Date.context_today, tracking=True)
    user_id = fields.Many2one('res.users', string='Comercial', default=lambda self: self.env.user, tracking=True, index=True)
    notes = fields.Text(string='Observaciones')
    state = fields.Selection(ls_state, string='Estado', required=True, default='draft', copy=False, tracking=True, index=True)
    total_requests = fields.Integer(string='Total Solicitudes del Cliente', compute='_compute_total_requests', store=False)

    @api.constrains('quantity')
    def _check_quantity(self):
        """
        Verifica que la cantidad sea positiva.

        Args:
            self: Conjunto de registros a validar.

        Raises:
            ValidationError: Si la cantidad es menor o igual a cero.
        """
        for record in self:
            if record.quantity <= 0:
                raise ValidationError(_('La cantidad debe ser mayor que cero.'))

    @api.depends('partner_id')
    def _compute_total_requests(self):
        """
        Calcula el número total de solicitudes de muestra para el cliente.

        Propósito: Mantener informado al comercial sobre el historial de
        solicitudes del cliente, independientemente del estado de cada una.

        Comportamiento: Cuenta todos los registros de product.sample.request
        asociados al mismo partner_id, incluyendo todos los estados.
        Se recalcula cada vez que cambia el partner_id del registro.

        Args:
            self: Conjunto de registros a procesar.

        Returns:
            None. Asigna el valor directamente al campo total_requests.
        """
        for record in self:
            if record.partner_id:
                record.total_requests = self.search_count([('partner_id', '=', record.partner_id.id)])
            else:
                record.total_requests = 0

    def action_confirm(self):
        """
        Confirma la solicitud de muestra y asigna la secuencia automática.

        Propósito: Avanzar el estado de 'draft' a 'confirmed' y generar la
        referencia única con formato MUESTRA/YYYY/XXXX usando la secuencia
        de Odoo configurada en data/sequences.xml.

        Comportamiento: Valida que la cantidad sea positiva antes de confirmar.
        Si el nombre aún es 'Nuevo' (o su traducción), solicita la siguiente
        referencia de secuencia. Registra el cambio de estado en el chatter.

        Args:
            self: Conjunto de registros en estado 'draft'.

        Raises:
            UserError: Si la cantidad es 0 o negativa.

        Returns:
            None.
        """
        for record in self:
            if record.quantity <= 0:
                raise UserError(_(
                    'No se puede confirmar la solicitud "%s": '
                    'la cantidad debe ser mayor que cero.'
                ) % record.name)
            if record.name == _('Nuevo') or record.name == 'Nuevo':
                record.name = self.env['ir.sequence'].next_by_code(
                    'product.sample.request'
                ) or _('Nuevo')
            record.state = 'confirmed'

    def action_send(self):
        """
        Marca la solicitud como enviada al cliente.

        Propósito: Avanzar el estado de 'confirmed' a 'sent', indicando que
        la muestra física ha sido despachada al cliente.

        Comportamiento: Emite una advertencia (no bloqueo) si el producto
        no tiene stock disponible en la ubicación interna. El flujo continúa
        aunque no haya stock suficiente.

        Args:
            self: Conjunto de registros en estado 'confirmed'.

        Returns:
            dict o None. Si hay advertencia de stock retorna un dict de tipo
            'ir.actions.client' con la notificación; de lo contrario None.
        """
        warning_messages = []
        stock_installed = _is_stock_installed(self.env)
        for record in self:
            if stock_installed:
                qty_available = record._get_sample_available_qty()
                if qty_available <= 0 or qty_available < record.quantity:
                    warning_messages.append(_(
                        'El producto "%s" tiene stock disponible %.2f unidades, '
                        'pero se solicitan %.2f unidades.'
                    ) % (record.product_id.display_name, qty_available, record.quantity))
            record.state = 'sent'

        if warning_messages:
            return {
                'type': 'ir.actions.client',
                'tag': 'display_notification',
                'params': {
                    'title': _('Advertencia de Stock'),
                    'message': '\n'.join(warning_messages),
                    'type': 'warning',
                    'sticky': True,
                },
            }

    def _get_sample_available_qty(self):
        """
        Obtiene la cantidad disponible del producto para evaluar el envío.

        Propósito: Centralizar la lectura del stock disponible para la lógica
        de envío de muestras, usando el comportamiento estándar de Odoo 16.

        Comportamiento: Si existe la ubicación principal de stock interno,
        consulta el producto en ese contexto. Prioriza ``free_qty`` cuando el
        campo existe, ya que representa stock realmente disponible; en su
        defecto usa ``qty_available``. Si el módulo ``stock`` no está cargado,
        retorna ``0.0``.

        Args:
            self: Registro único de ``product.sample.request``. Se asume ensure_one().

        Returns:
            float: Cantidad disponible para advertir el envío de la muestra.
        """
        self.ensure_one()
        if not _is_stock_installed(self.env):
            return 0.0

        stock_location = self.env.ref(
            'stock.stock_location_stock', raise_if_not_found=False
        )
        context = {'location': stock_location.id} if stock_location else {}
        product = self.product_id.with_context(**context)

        if 'free_qty' in product._fields:
            return product.free_qty
        if 'qty_available' in product._fields:
            return product.qty_available
        return 0.0

    def action_receive(self):
        """
        Marca la solicitud como recibida por el cliente.

        Propósito: Avanzar el estado de 'sent' a 'received', estado final
        positivo del flujo.

        Args:
            self: Conjunto de registros en estado 'sent'.

        Returns:
            None.
        """
        for record in self:
            record.state = 'received'

    def action_back_to_draft(self):
        """
        Devuelve la solicitud al estado borrador.

        Propósito: Permitir la corrección de solicitudes confirmadas antes
        de su despacho. Solo disponible desde el estado 'confirmed'.

        Args:
            self: Conjunto de registros en estado 'confirmed'.

        Returns:
            None.
        """
        for record in self:
            record.state = 'draft'

    def action_cancel(self):
        """
        Cancela la solicitud de muestra.

        Propósito: Marcar la solicitud como cancelada. Disponible desde los
        estados 'draft' y 'confirmed'. Solo el grupo 'Administrador' puede
        ejecutar esta acción (controlado a nivel de vista y de permisos).

        Args:
            self: Conjunto de registros en estado 'draft' o 'confirmed'.

        Returns:
            None.
        """
        for record in self:
            record.state = 'cancelled'

    def action_reject(self):
        """
        Abre el wizard para rechazar la solicitud con motivo obligatorio.

        Propósito: En lugar de rechazar directamente, se abre un wizard
        que solicita el motivo del rechazo y lo almacena en el campo 'notes'.
        Solo disponible desde el estado 'sent'.

        Args:
            self: Conjunto de registros en estado 'sent'.

        Returns:
            dict: Acción de ventana que abre el wizard reject_wizard con
            el contexto del registro activo.
        """
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Motivo de Rechazo'),
            'res_model': 'product.sample.request.reject.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'default_sample_request_id': self.id,
            },
        }

    @api.model_create_multi
    def create(self, vals_list):
        """
        Override del método create para asegurar el valor 'Nuevo' en el nombre.

        Propósito: Garantizar que al crear un registro en borrador el campo
        name muestre 'Nuevo' hasta que sea confirmado y reciba la secuencia.

        Comportamiento: Si en el vals no viene el campo name (o viene vacío),
        se asigna la cadena 'Nuevo'. La secuencia real se asigna en
        action_confirm().

        Args:
            vals_list (list[dict]): Lista de diccionarios con los valores
                para crear cada registro.

        Returns:
            ProductSampleRequest: Conjunto de registros creados.
        """
        for vals in vals_list:
            if not vals.get('name') or vals['name'] == _('Nuevo'):
                vals['name'] = _('Nuevo')
        return super().create(vals_list)
