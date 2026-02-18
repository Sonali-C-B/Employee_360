# -*- coding: utf-8 -*-
from odoo import models, fields, api


class KpiTarget(models.Model):
    _name = 'kpi.target'
    _description = 'KPI Target'
    _sql_constraints = [
        ('unique_employee_period', 'UNIQUE(employee_id, period_id)',
         'Each employee can have only one target per period!')
    ]

    employee_id = fields.Many2one('hr.employee', string='Employee', required=True)
    period_id = fields.Many2one('kpi.target.period', string='Period', required=True)
    period_type = fields.Selection(related='period_id.period_type', string='Period Type', store=True)
    state = fields.Selection([
        ('draft', 'Draft'),
        ('confirmed', 'Confirmed'),
        ('done', 'Done'),
    ], string='State', default='draft')

    # Link to team target (optional — set when this record belongs to a team)
    manager_target_id = fields.Many2one(
        'kpi.manager.target', string='Team Target',
        ondelete='cascade', index=True,
        help='If set, this individual target belongs to the manager\'s team target.')

    item_ids = fields.One2many('kpi.target.item', 'target_id', string='Target Items')
    actual_ids = fields.One2many('kpi.actual', 'target_id', string='Actual Entries')

    # ─── Target fields (editable) ──────────────────────────────────────────────
    target_sales = fields.Float(string='Target Sales', default=0.0)
    target_visits = fields.Float(string='Target Visits', default=0.0)
    target_new_dealers = fields.Float(string='Target New Dealers', default=0.0)
    target_payment_collected = fields.Float(string='Target Payment Collected', default=0.0)
    target_complaints_solved = fields.Float(string='Target Complaints Solved', default=0.0)

    # ─── Actual fields (computed from manual entries + system data) ────────────
    actual_sales = fields.Float(string='Actual Sales', compute='_compute_actuals', store=True)
    actual_visits = fields.Float(string='Actual Visits', compute='_compute_actuals', store=True)
    actual_new_dealers = fields.Float(string='Actual New Dealers', compute='_compute_actuals', store=True)
    actual_payment_collected = fields.Float(string='Actual Payment Collected', compute='_compute_actuals', store=True)
    actual_complaints_solved = fields.Float(string='Actual Complaints Solved', compute='_compute_actuals', store=True)

    # ─── Achievement % fields (computed) ──────────────────────────────────────
    achievement_sales = fields.Float(string='Achievement Sales %', compute='_compute_achievements', store=True)
    achievement_visits = fields.Float(string='Achievement Visits %', compute='_compute_achievements', store=True)
    achievement_new_dealers = fields.Float(string='Achievement New Dealers %', compute='_compute_achievements', store=True)
    achievement_payment_collected = fields.Float(string='Achievement Payment Collected %', compute='_compute_achievements', store=True)
    achievement_complaints_solved = fields.Float(string='Achievement Complaints Solved %', compute='_compute_achievements', store=True)
    overall_achievement = fields.Float(string='Overall Achievement %', compute='_compute_achievements', store=True)

    # ──────────────────────────────────────────────────────────────────────────
    # Compute: Actuals from manual entries + system data
    # ──────────────────────────────────────────────────────────────────────────

    @api.depends('actual_ids', 'actual_ids.kpi_type', 'actual_ids.value',
                 'employee_id', 'period_id')
    def _compute_actuals(self):
        for record in self:
            # Start from manual kpi.actual entries
            actuals = {
                'sales': 0.0,
                'visits': 0.0,
                'new_dealers': 0.0,
                'payment_collected': 0.0,
                'complaints_solved': 0.0,
            }
            for entry in record.actual_ids:
                if entry.kpi_type in actuals:
                    actuals[entry.kpi_type] += entry.value

            # ── Augment with live system data (if related modules are installed) ──

            employee = record.employee_id
            period = record.period_id

            if employee and period and period.date_from and period.date_to:

                # Sales actuals from sale.order (requires 'sale' module)
                if 'sale.order' in self.env:
                    try:
                        orders = self.env['sale.order'].search([
                            ('user_id.employee_ids', 'in', employee.id),
                            ('date_order', '>=', str(period.date_from) + ' 00:00:00'),
                            ('date_order', '<=', str(period.date_to) + ' 23:59:59'),
                            ('state', 'in', ['sale', 'done']),
                        ])
                        system_sales = sum(orders.mapped('amount_total'))
                        # Use system value when greater (prevents double-count if manually entered too)
                        if system_sales > actuals['sales']:
                            actuals['sales'] = system_sales
                    except Exception:
                        pass

                # Visits actuals from visit.model (requires 'employee_dashboard' module)
                if 'visit.model' in self.env:
                    try:
                        visits = self.env['visit.model'].search([
                            ('employee_id', '=', employee.id),
                            ('actual_start_time', '>=', str(period.date_from) + ' 00:00:00'),
                            ('actual_start_time', '<=', str(period.date_to) + ' 23:59:59'),
                            ('status', '=', 'completed'),
                        ])
                        system_visits = len(visits)
                        if system_visits > actuals['visits']:
                            actuals['visits'] = float(system_visits)
                    except Exception:
                        pass

            record.actual_sales = actuals['sales']
            record.actual_visits = actuals['visits']
            record.actual_new_dealers = actuals['new_dealers']
            record.actual_payment_collected = actuals['payment_collected']
            record.actual_complaints_solved = actuals['complaints_solved']

    # ──────────────────────────────────────────────────────────────────────────
    # Compute: Achievement percentages
    # ──────────────────────────────────────────────────────────────────────────

    @api.depends(
        'target_sales', 'target_visits', 'target_new_dealers',
        'target_payment_collected', 'target_complaints_solved',
        'actual_sales', 'actual_visits', 'actual_new_dealers',
        'actual_payment_collected', 'actual_complaints_solved',
    )
    def _compute_achievements(self):
        for record in self:
            record.achievement_sales = (
                record.actual_sales / record.target_sales * 100) if record.target_sales else 0.0
            record.achievement_visits = (
                record.actual_visits / record.target_visits * 100) if record.target_visits else 0.0
            record.achievement_new_dealers = (
                record.actual_new_dealers / record.target_new_dealers * 100) if record.target_new_dealers else 0.0
            record.achievement_payment_collected = (
                record.actual_payment_collected / record.target_payment_collected * 100) if record.target_payment_collected else 0.0
            record.achievement_complaints_solved = (
                record.actual_complaints_solved / record.target_complaints_solved * 100) if record.target_complaints_solved else 0.0

            achievements = []
            for target_val, ach_val in [
                (record.target_sales, record.achievement_sales),
                (record.target_visits, record.achievement_visits),
                (record.target_new_dealers, record.achievement_new_dealers),
                (record.target_payment_collected, record.achievement_payment_collected),
                (record.target_complaints_solved, record.achievement_complaints_solved),
            ]:
                if target_val > 0:
                    achievements.append(ach_val)

            record.overall_achievement = sum(achievements) / len(achievements) if achievements else 0.0

    # ──────────────────────────────────────────────────────────────────────────
    # Sync target items (denormalized)
    # ──────────────────────────────────────────────────────────────────────────

    def sync_target_items(self):
        """Sync denormalized target fields to kpi.target.item records."""
        for record in self:
            kpi_mapping = {
                'sales': record.target_sales,
                'visits': record.target_visits,
                'new_dealers': record.target_new_dealers,
                'payment_collected': record.target_payment_collected,
                'complaints_solved': record.target_complaints_solved,
            }
            for kpi_type, target_value in kpi_mapping.items():
                existing = record.item_ids.filtered(lambda i: i.kpi_type == kpi_type)
                if existing:
                    existing.write({'target_value': target_value})
                else:
                    self.env['kpi.target.item'].create({
                        'target_id': record.id,
                        'kpi_type': kpi_type,
                        'target_value': target_value,
                    })

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        records.sync_target_items()
        return records

    def write(self, vals):
        result = super().write(vals)
        target_fields = [
            'target_sales', 'target_visits', 'target_new_dealers',
            'target_payment_collected', 'target_complaints_solved',
        ]
        if any(f in vals for f in target_fields):
            self.sync_target_items()
        return result

    # ──────────────────────────────────────────────────────────────────────────
    # State transitions
    # ──────────────────────────────────────────────────────────────────────────

    def action_confirm(self):
        self.write({'state': 'confirmed'})

    def action_done(self):
        self.write({'state': 'done'})

    def action_reset_draft(self):
        self.write({'state': 'draft'})

    # ──────────────────────────────────────────────────────────────────────────
    # OWL Dashboard RPC methods
    # ──────────────────────────────────────────────────────────────────────────

    @api.model
    def get_kpi_dashboard_data(self, period_id=None):
        """Return dashboard data including individual and team targets."""
        domain = [('period_id', '=', period_id)] if period_id else []
        targets = self.search(domain)

        kpi_types = [
            {'key': 'sales', 'label': 'Sales'},
            {'key': 'visits', 'label': 'Visits'},
            {'key': 'new_dealers', 'label': 'New Dealers'},
            {'key': 'payment_collected', 'label': 'Payment Collected'},
            {'key': 'complaints_solved', 'label': 'Complaints Solved'},
        ]

        rows = []
        for target in targets:
            rows.append({
                'id': target.id,
                'employee_id': target.employee_id.id,
                'employee_name': target.employee_id.name,
                'period_id': target.period_id.id,
                'period_name': target.period_id.name,
                'state': target.state,
                'manager_target_id': target.manager_target_id.id or False,
                'targets': {
                    'sales': target.target_sales,
                    'visits': target.target_visits,
                    'new_dealers': target.target_new_dealers,
                    'payment_collected': target.target_payment_collected,
                    'complaints_solved': target.target_complaints_solved,
                },
                'actuals': {
                    'sales': target.actual_sales,
                    'visits': target.actual_visits,
                    'new_dealers': target.actual_new_dealers,
                    'payment_collected': target.actual_payment_collected,
                    'complaints_solved': target.actual_complaints_solved,
                },
                'achievements': {
                    'sales': target.achievement_sales,
                    'visits': target.achievement_visits,
                    'new_dealers': target.achievement_new_dealers,
                    'payment_collected': target.achievement_payment_collected,
                    'complaints_solved': target.achievement_complaints_solved,
                    'overall': target.overall_achievement,
                },
            })

        periods = self.env['kpi.target.period'].search([], order='date_from desc')
        return {
            'rows': rows,
            'kpi_types': kpi_types,
            'periods': [{'id': p.id, 'name': p.name} for p in periods],
        }

    @api.model
    def save_target_value(self, target_id, kpi_key, value):
        """RPC: save a single target value from the OWL dashboard."""
        target = self.browse(target_id)
        if not target.exists():
            return {'success': False, 'error': 'Target not found'}
        field_name = f'target_{kpi_key}'
        if not hasattr(target, field_name):
            return {'success': False, 'error': 'Invalid KPI key'}
        try:
            target.write({field_name: float(value)})
            return {
                'success': True,
                'actual': getattr(target, f'actual_{kpi_key}'),
                'achievement': getattr(target, f'achievement_{kpi_key}'),
            }
        except Exception as e:
            return {'success': False, 'error': str(e)}
