from odoo import models, fields, api

class BeatModule(models.Model):
    _name = 'beat.module'
    _description = 'Beat Module'
    _order = 'beat_number'

    beat_number = fields.Char(
    string='Beat Number', 
    required=True, 
    copy=False, 
    readonly=True, 
    default='New'
)
    name = fields.Char(string='Name', required=True)
    employee_id = fields.Many2one('hr.employee', string='Employee', required=True)
    beat_date = fields.Date(string='Beat Date')
    beat_line_ids = fields.One2many(
        'beat.line',
        'beat_id',
        string="Beat Lines"
    )
    customer_count = fields.Integer(
        string='Customer Count',
        compute='_compute_customer_count',
        store=True
    )
    
    @api.depends('beat_line_ids')
    def _compute_customer_count(self):
        for record in self:
            record.customer_count = len(record.beat_line_ids)

    @api.model
    def create(self, vals):
        if not vals.get('beat_number') or vals.get('beat_number') == 'New':
            vals['beat_number'] = self.env['ir.sequence'].next_by_code('beat.module.sequence') or 'New'
        return super(BeatModule, self).create(vals)

    def name_get(self):
        result = []
        for record in self:
            name = f"[{record.beat_number}] {record.name}"
            result.append((record.id, name))
        return result


class BeatLine(models.Model):
    _name = 'beat.line'
    _description = 'Beat Line'
    _order = 'sequence, id'

    beat_id = fields.Many2one('beat.module', string='Beat', required=True, ondelete='cascade')
    sequence = fields.Integer(string='Sequence', default=10)
    partner_id = fields.Many2one('res.partner', string='Customer', required=True)
    partner_phone = fields.Char(
        string='Phone',
        related='partner_id.phone',
        readonly=True,
        store=True
    )
    partner_mobile = fields.Char(
        string='Mobile',
        related='partner_id.mobile',
        readonly=True,
        store=True
    )
    partner_email = fields.Char(
        string='Email',
        related='partner_id.email',
        readonly=True,
        store=True
    )
    notes = fields.Text(string='Notes')

    @api.onchange('partner_id')
    def _onchange_partner_id(self):
        """Auto-fill phone and email when partner is selected"""
        if self.partner_id:
            pass

    _sql_constraints = [
        ('unique_partner_beat', 'unique(beat_id, partner_id)', 
         'This customer is already assigned to this beat!')
    ]


class ResPartner(models.Model):
    _inherit = "res.partner"

    beat_line_ids = fields.One2many(
        'beat.line',
        'partner_id',
        string="Beat Assignments"
    )
    beat_count = fields.Integer(
        string='Beat Count',
        compute='_compute_beat_count'
    )

    def _compute_beat_count(self):
        for record in self:
            record.beat_count = len(record.beat_line_ids)

