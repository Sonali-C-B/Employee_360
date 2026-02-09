# -*- coding: utf-8 -*-
from odoo import models, fields, api

class SaleOrderLine(models.Model):
    _inherit = 'sale.order.line'

    visit_id = fields.Many2one('visit.model', string='Visit', related='order_id.visit_id', store=True, readonly=True)

class SaleOrder(models.Model):
    _inherit = 'sale.order'

    visit_id = fields.Many2one('visit.model', string='Visit', ondelete='set null')
    beat_id = fields.Many2one('beat.module', string='Beat', related='visit_id.beat_id', store=True, readonly=True)
    
    @api.model
    def create(self, vals):
        order = super(SaleOrder, self).create(vals)
        # If created from visit context, link it
        if self._context.get('visit_id') and not order.visit_id:
            order.visit_id = self._context.get('visit_id')
        return order