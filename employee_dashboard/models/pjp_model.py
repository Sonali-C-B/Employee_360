# -*- coding: utf-8 -*-
from odoo import models, fields, api
from datetime import datetime, timedelta
from dateutil.relativedelta import relativedelta
from collections import OrderedDict
import logging

_logger = logging.getLogger(__name__)


class HrEmployee(models.Model):
    _inherit = 'hr.employee'

    def rotate_beats_in_month(self, month, year, rotation_frequency):
        """
        Rotate beats within a specific month based on rotation frequency
        
        :param month: Month number (1-12)
        :param year: Year
        :param rotation_frequency: Number of days for one complete rotation cycle
        :return: dict with success status and message
        """
        # Get first and last day of the month
        first_day = datetime(year, month, 1).date()
        if month == 12:
            last_day = datetime(year + 1, 1, 1).date() - timedelta(days=1)
        else:
            last_day = datetime(year, month + 1, 1).date() - timedelta(days=1)
        
        days_in_month = (last_day - first_day).days + 1

        # Get all beats with assigned dates in this month
        beats_with_dates = self.env['beat.module'].search([
            ('employee_id', '=', self.id),
            ('beat_date', '>=', first_day),
            ('beat_date', '<=', last_day),
            ('beat_date', '!=', False)
        ], order='beat_date asc')

        if not beats_with_dates:
            return {
                'success': False,
                'message': f'No beats assigned in {first_day.strftime("%B %Y")}. Please assign beats to dates first.'
            }

        # Get unique beats (preserve order of first occurrence)
        beats_dict = OrderedDict()
        for beat in beats_with_dates:
            if beat.id not in beats_dict:
                beats_dict[beat.id] = beat

        beats = list(beats_dict.values())
        total_beats = len(beats)

        # Validate rotation frequency
        if rotation_frequency < total_beats:
            return {
                'success': False,
                'message': f'Rotation frequency ({rotation_frequency}) must be at least equal to number of beats ({total_beats}).'
            }

        # Clear all existing assignments for this employee in this month
        self.env['beat.module'].search([
            ('employee_id', '=', self.id),
            ('beat_date', '>=', first_day),
            ('beat_date', '<=', last_day)
        ]).write({'beat_date': False})

        # Apply rotation pattern
        current_date = first_day
        assignments_made = 0
        new_beats_created = 0
        rotation_cycles = 0

        while current_date <= last_day:
            # Calculate position in rotation cycle
            day_in_cycle = assignments_made % rotation_frequency
            
            # Check if this day should have a beat assigned
            if day_in_cycle < total_beats:
                beat_index = day_in_cycle
                original_beat = beats[beat_index]
                
                # Check if this is the first use of this beat
                if rotation_cycles == 0:
                    # First cycle: use original beat
                    original_beat.write({'beat_date': current_date})
                else:
                    # Subsequent cycles: create NEW beat with same customers
                    beat_lines = self.env['beat.line'].search([
                        ('beat_id', '=', original_beat.id)
                    ])
                    
                    # Create new beat
                    new_beat = self.env['beat.module'].create({
                        'name': f"{original_beat.name} (Rotation {rotation_cycles + 1})",
                        'employee_id': self.id,
                        'beat_date': current_date,
                    })
                    
                    # Clone beat lines to new beat
                    for line in beat_lines:
                        self.env['beat.line'].create({
                            'beat_id': new_beat.id,
                            'partner_id': line.partner_id.id,
                            'sequence': line.sequence,
                            'notes': line.notes,
                        })
                    
                    new_beats_created += 1
            # else: Empty day in rotation cycle (no beat assigned)
            
            current_date += timedelta(days=1)
            assignments_made += 1
            
            # Check if we completed a full rotation cycle
            if assignments_made > 0 and assignments_made % rotation_frequency == 0:
                rotation_cycles += 1

        beats_assigned = assignments_made - (assignments_made // rotation_frequency) * (rotation_frequency - total_beats)
        empty_days = assignments_made - beats_assigned

        return {
            'success': True,
            'message': f'Rotation completed: {total_beats} beats rotated with frequency {rotation_frequency} days. Assigned {beats_assigned} beats, {empty_days} empty days. Created {new_beats_created} new beats.',
            'beats_assigned': beats_assigned,
            'empty_days': empty_days,
            'new_beats_created': new_beats_created,
        }

    def create_pjp_from_calendar(self, start_date, end_date):
        """
        Create ONE PJP with multiple items from calendar beats
        Only includes FUTURE dates (today and onwards)
        Single beat per day - creates NEW beat records for each PJP item
        """
        # Convert string dates to date objects
        if isinstance(start_date, str):
            start_date = datetime.strptime(start_date, '%Y-%m-%d').date()
        if isinstance(end_date, str):
            end_date = datetime.strptime(end_date, '%Y-%m-%d').date()

        # Get today's date
        today = fields.Date.today()

        # Validate dates
        if start_date < today:
            return {
                'success': False,
                'message': f'Start date cannot be in the past. Please select {today} or a future date.'
            }

        if end_date < start_date:
            return {
                'success': False,
                'message': 'End date must be on or after start date.'
            }

        # Get all beats with assigned dates for this employee in date range (future dates only)
        beats_with_dates = self.env['beat.module'].search([
            ('employee_id', '=', self.id),
            ('beat_date', '!=', False),
            ('beat_date', '>=', start_date),
            ('beat_date', '<=', end_date),
            ('beat_date', '>=', today)
        ], order='beat_date asc')

        if not beats_with_dates:
            return {
                'success': False,
                'message': f'No beats found with assigned future dates between {start_date} and {end_date}. Please assign beats to dates in calendar view first.'
            }

        # Create ONE PJP for the entire date range
        pjp = self.env['pjp.model'].create({
            'name': f'PJP - {self.name} - {start_date} to {end_date}',
            'employee_id': self.id,
            'start_date': start_date,
            'end_date': end_date,
            'state': 'draft',
        })

        # Create PJP items with NEW beats
        pjp_items = []
        sequence = 10
        dates_processed = set()
        
        for original_beat in beats_with_dates:
            beat_date = original_beat.beat_date
            
            if beat_date in dates_processed:
                continue
            
            dates_processed.add(beat_date)
            
            # CREATE NEW BEAT for PJP item
            new_beat = self.env['beat.module'].create({
                'name': f"{original_beat.name} (PJP)",
                'employee_id': self.id,
                'beat_date': beat_date,
            })
            
            # Clone all beat lines
            beat_lines = self.env['beat.line'].search([
                ('beat_id', '=', original_beat.id)
            ])
            
            for line in beat_lines:
                self.env['beat.line'].create({
                    'beat_id': new_beat.id,
                    'partner_id': line.partner_id.id,
                    'sequence': line.sequence,
                    'notes': line.notes,
                })
            
            # Create PJP item
            pjp_items.append({
                'pjp_id': pjp.id,
                'employee_id': self.id,
                'assigned_beat_id': new_beat.id,
                'date': beat_date,
                'sequence': sequence,
                'status': 'draft',
            })
            sequence += 10

        if pjp_items:
            self.env['pjp.item'].create(pjp_items)

        months_span = (end_date.year - start_date.year) * 12 + (end_date.month - start_date.month) + 1

        return {
            'success': True,
            'pjp_id': pjp.id,
            'pjp_items_count': len(pjp_items),
            'message': f'PJP created successfully! Total: {len(pjp_items)} items with {len(pjp_items)} new beats across {months_span} month(s)'
        }


class BeatModule(models.Model):
    _inherit = 'beat.module'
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
    beat_date = fields.Date(string='Assigned Date', help='Date assigned via calendar drag and drop')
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
        if 'beat_date' not in vals or not vals.get('beat_date'):
            vals['beat_date'] = fields.Date.today()
        
        if not vals.get('beat_number') or vals.get('beat_number') == 'New':
            vals['beat_number'] = self.env['ir.sequence'].next_by_code('beat.module.sequence') or 'New'
        
        return super(BeatModule, self).create(vals)

    def name_get(self):
        result = []
        for record in self:
            name = f"[{record.beat_number}] {record.name}"
            result.append((record.id, name))
        return result

    status = fields.Selection([
        ('draft', 'Draft'),
        ('pending', 'Pending'),
        ('in_progress', 'In Progress'),
        ('completed', 'Completed'),
        ('swapped', 'Swapped'),
    ], string='Status', default='pending', tracking=True)
    
    swap_reason = fields.Text(string='Swap Reason')
    swapped_date = fields.Datetime(string='Swapped Date')
    swapped_to_beat_id = fields.Many2one('beat.module', string='Swapped To Beat')
    swapped_from_beat_id = fields.Many2one('beat.module', string='Swapped From Beat')
    swap_history = fields.Text(string='Swap History', compute='_compute_swap_history', store=False)
    
    @api.depends('swap_reason', 'swapped_date', 'swapped_to_beat_id', 'swapped_from_beat_id')
    def _compute_swap_history(self):
        for record in self:
            if record.status == 'swapped' and record.swap_reason:
                history = f"Swapped on {record.swapped_date}\n"
                history += f"Reason: {record.swap_reason}\n"
                if record.swapped_to_beat_id:
                    history += f"Swapped to: {record.swapped_to_beat_id.beat_number} - {record.swapped_to_beat_id.name}"
                record.swap_history = history
            elif record.swapped_from_beat_id:
                record.swap_history = f"Swapped from: {record.swapped_from_beat_id.beat_number}"
            else:
                record.swap_history = ""
    
    def action_start_beat(self):
        self.ensure_one()
        if self.status in ['pending', 'draft']:
            self.status = 'in_progress'
            _logger.info(f"Beat {self.beat_number} started")
            return True
        return False

    def action_complete_beat(self):
        self.ensure_one()
        if self.status == 'in_progress':
            self.status = 'completed'
            _logger.info(f"Beat {self.beat_number} completed")
            return True
        return False
        
    def action_swap_beat(self, new_beat_id, reason):
        self.ensure_one()
        
        if not new_beat_id or not reason:
            return {'success': False, 'error': 'New beat ID and reason are required'}
        
        new_beat = self.env['beat.module'].browse(new_beat_id)
        
        if not new_beat.exists():
            return {'success': False, 'error': 'Selected beat does not exist'}
        
        if new_beat.status == 'in_progress':
            return {'success': False, 'error': 'Selected beat is already in progress'}
        
        self.write({
            'status': 'swapped',
            'swap_reason': reason,
            'swapped_date': fields.Datetime.now(),
            'swapped_to_beat_id': new_beat.id,
        })
        
        new_beat.write({
            'status': 'in_progress',
            'swapped_from_beat_id': self.id,
        })
        
        return {
            'success': True,
            'message': f'Beat successfully swapped and started: {new_beat.beat_number}',
            'new_beat_id': new_beat.id,
            'new_beat_name': new_beat.name,
            'new_beat_number': new_beat.beat_number,
        }


class BeatLine(models.Model):
    _inherit = 'beat.line'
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


class PJPModel(models.Model):
    _name = 'pjp.model'
    _description = 'Permanent Journey Plan'
    _order = 'start_date desc'

    name = fields.Char(string='PJP Name', required=True, compute='_compute_name', store=True, readonly=False)
    employee_id = fields.Many2one('hr.employee', string='Employee', required=True, index=True)
    start_date = fields.Date(string='Start Date', required=True)
    end_date = fields.Date(string='End Date', required=True)
   
    pjp_item_ids = fields.One2many('pjp.item', 'pjp_id', string='PJP Items')
    pjp_item_count = fields.Integer(string='Total Items', compute='_compute_pjp_item_count')
    
    state = fields.Selection([
        ('draft', 'Draft'),
        ('approved', 'Approved'),
        ('active', 'Active'),
        ('completed', 'Completed'),
        ('cancelled', 'Cancelled'),
    ], string='Status', default='draft', required=True)
    
    notes = fields.Text(string='Notes')

    @api.depends('employee_id')
    def _compute_name(self):
        for record in self:
            if record.employee_id:
                record.name = f"PJP - {record.employee_id.name}"
            else:
                record.name = 'New PJP'
    
    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if 'name' not in vals or not vals.get('name'):
                employee = self.env['hr.employee'].browse(vals.get('employee_id'))
                if employee:
                    vals['name'] = f"PJP - {employee.name}"
                else:
                    vals['name'] = 'New PJP'
        return super(PJPModel, self).create(vals_list)

    @api.depends('pjp_item_ids')
    def _compute_pjp_item_count(self):
        for record in self:
            record.pjp_item_count = len(record.pjp_item_ids)

    def action_approve(self):
        self.write({'state': 'approved'})
        return True

    def action_activate(self):
        self.write({'state': 'active'})
        return True

    def action_complete(self):
        self.write({'state': 'completed'})
        return True

    def action_cancel(self):
        self.write({'state': 'cancelled'})
        return True


class PJPItem(models.Model):
    _name = 'pjp.item'
    _description = 'PJP Item'
    _order = 'date asc, sequence asc'

    name = fields.Char(string='PJP Item Name', compute='_compute_name', store=True, readonly=False)
    pjp_id = fields.Many2one('pjp.model', string='PJP', required=True, ondelete='cascade', index=True)
    employee_id = fields.Many2one(related='pjp_id.employee_id', string='Employee', store=True, readonly=True)
    
    assigned_beat_id = fields.Many2one('beat.module', string='Assigned Beat', required=True)
    approved_beat_id = fields.Many2one('beat.module', string='Approved Beat')
    
    date = fields.Date(string='Date', required=True, index=True)
    sequence = fields.Integer(string='Sequence', default=10)
    
    status = fields.Selection([
        ('draft', 'Draft'),
        ('approved', 'Approved'),
        ('completed', 'Completed'),
        ('cancelled', 'Cancelled'),
    ], string='Status', default='draft', required=True)
    
    notes = fields.Text(string='Notes')
    created_date = fields.Datetime(string='Created Date', default=fields.Datetime.now, readonly=True)

    @api.depends('assigned_beat_id', 'date')
    def _compute_name(self):
        for record in self:
            if record.assigned_beat_id:
                record.name = f"{record.assigned_beat_id.name}"
            else:
                record.name = 'New PJP Item'
    
    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if 'name' not in vals or not vals.get('name'):
                beat = self.env['beat.module'].browse(vals.get('assigned_beat_id'))
                if beat:
                    vals['name'] = f"{beat.name}"
                else:
                    vals['name'] = 'New PJP Item'
        return super(PJPItem, self).create(vals_list)

    def action_approve(self):
        self.write({
            'status': 'approved',
            'approved_beat_id': self.assigned_beat_id.id
        })
        return True

    def action_complete(self):
        self.write({'status': 'completed'})
        return True

    def action_cancel(self):
        self.write({'status': 'cancelled'})
        return True