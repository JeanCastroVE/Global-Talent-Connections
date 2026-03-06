from odoo import fields, models, _
from odoo.exceptions import UserError


class ProductSampleRequestRejectWizard(models.TransientModel):
    """Wizard para capturar el motivo de rechazo de una solicitud de muestra."""

    _name = 'product.sample.request.reject.wizard'
    _description = 'Wizard: Motivo de Rechazo de Solicitud de Muestra'

    sample_request_id = fields.Many2one('product.sample.request', string='Solicitud de Muestra', required=True, readonly=True)
    rejection_reason = fields.Text(string='Motivo de Rechazo', required=True)

    def action_confirm_rejection(self):
        """
        Confirma el rechazo de la solicitud de muestra y guarda el motivo.

        Propósito: Ejecutar la transición de estado 'sent' → 'rejected',
        almacenando el motivo de rechazo ingresado en el wizard dentro del
        campo 'notes' de la solicitud original.

        Comportamiento: Valida que la solicitud esté en estado 'sent' antes
        de rechazarla. Concatena el motivo de rechazo al campo 'notes'
        existente para no perder observaciones previas. Registra el cambio
        en el chatter mediante tracking.

        Args:
            self: Registro único del wizard. Se asume ensure_one().

        Raises:
            UserError: Si la solicitud no se encuentra en estado 'sent'.

        Returns:
            dict: Acción de tipo 'ir.actions.act_window_close' para cerrar
            el wizard tras confirmar el rechazo.
        """
        self.ensure_one()
        request = self.sample_request_id
        if request.state != 'sent':
            raise UserError(_(
                'Solo se pueden rechazar solicitudes en estado "Enviado". '
                'El estado actual de "%s" es "%s".'
            ) % (request.name, dict(request._fields['state'].selection).get(request.state)))

        existing_notes = request.notes or ''
        separator = '\n\n' if existing_notes else ''
        request.write({
            'state': 'rejected',
            'notes': existing_notes + separator + _(
                'Motivo de rechazo: %s'
            ) % self.rejection_reason,
        })
        return {'type': 'ir.actions.act_window_close'}
