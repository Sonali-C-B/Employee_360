# -*- coding: utf-8 -*-
from odoo import models, fields, api
from odoo.exceptions import UserError, ValidationError


class KpiManagerTarget(models.Model):
    _name = 'kpi.manager.target'
    _description = 'KPI Team Target'
    _order = 'period_id desc, manager_id'
    _sql_constraints = [
        ('unique_manager_period', 'UNIQUE(manager_id, period_id)',
         'A manager can have only one team target per period!')
    ]

    name = fields.Char(string='Name', compute='_compute_name', store=True)
    manager_id = fields.Many2one('hr.employee', string='Manager', required=True, index=True)
    period_id = fields.Many2one('kpi.target.period', string='Period', required=True, index=True)
    period_type = fields.Selection(related='period_id.period_type', string='Period Type', store=True)
    state = fields.Selection([
        ('draft', 'Draft'),
        ('confirmed', 'Confirmed'),
        ('done', 'Done'),
    ], string='State', default='draft')

    assignment_mode = fields.Selection([
        ('distribute', 'Distribute Total Among Members'),
        ('individual', 'Assign Individually Per Member'),
    ], string='Assignment Mode', default='distribute', required=True,
        help="Distribute: Enter a total team target and allocate it among team members.\n"
             "Individual: Set a separate target for each member independently.")

    # ─── Total targets (input for Distribute mode) ────────────────────────────
    total_target_sales = fields.Float(string='Total Target Sales', default=0.0)
    total_target_visits = fields.Float(string='Total Target Visits', default=0.0)
    total_target_new_dealers = fields.Float(string='Total Target New Dealers', default=0.0)
    total_target_payment_collected = fields.Float(string='Total Target Payment Collected', default=0.0)
    total_target_complaints_solved = fields.Float(string='Total Target Complaints Solved', default=0.0)

    # ─── Member targets (linked kpi.target records) ───────────────────────────
    member_target_ids = fields.One2many('kpi.target', 'manager_target_id', string='Member Targets')
    member_count = fields.Integer(string='Team Members', compute='_compute_member_count', store=True)

    # ─── Computed sum of member allocations ───────────────────────────────────
    team_allocated_sales = fields.Float(
        string='Allocated Sales', compute='_compute_team_totals', store=True)
    team_allocated_visits = fields.Float(
        string='Allocated Visits', compute='_compute_team_totals', store=True)
    team_allocated_new_dealers = fields.Float(
        string='Allocated New Dealers', compute='_compute_team_totals', store=True)
    team_allocated_payment_collected = fields.Float(
        string='Allocated Payment', compute='_compute_team_totals', store=True)
    team_allocated_complaints_solved = fields.Float(
        string='Allocated Complaints', compute='_compute_team_totals', store=True)

    # ─── Computed team actuals (sum of all members' actuals) ──────────────────
    team_actual_sales = fields.Float(
        string='Team Actual Sales', compute='_compute_team_actuals', store=True)
    team_actual_visits = fields.Float(
        string='Team Actual Visits', compute='_compute_team_actuals', store=True)
    team_actual_new_dealers = fields.Float(
        string='Team Actual New Dealers', compute='_compute_team_actuals', store=True)
    team_actual_payment_collected = fields.Float(
        string='Team Actual Payment', compute='_compute_team_actuals', store=True)
    team_actual_complaints_solved = fields.Float(
        string='Team Actual Complaints', compute='_compute_team_actuals', store=True)

    # ─── Team achievement percentages ─────────────────────────────────────────
    team_achievement_sales = fields.Float(
        string='Team Achievement Sales %', compute='_compute_team_achievement', store=True)
    team_achievement_visits = fields.Float(
        string='Team Achievement Visits %', compute='_compute_team_achievement', store=True)
    team_achievement_new_dealers = fields.Float(
        string='Team Achievement New Dealers %', compute='_compute_team_achievement', store=True)
    team_achievement_payment_collected = fields.Float(
        string='Team Achievement Payment %', compute='_compute_team_achievement', store=True)
    team_achievement_complaints_solved = fields.Float(
        string='Team Achievement Complaints %', compute='_compute_team_achievement', store=True)
    team_overall_achievement = fields.Float(
        string='Team Overall Achievement %', compute='_compute_team_achievement', store=True)

    # ─── Allocation balance warnings (distribute mode) ───────────────────────
    unallocated_sales = fields.Float(
        string='Unallocated Sales', compute='_compute_unallocated', store=True)
    unallocated_visits = fields.Float(
        string='Unallocated Visits', compute='_compute_unallocated', store=True)
    unallocated_new_dealers = fields.Float(
        string='Unallocated New Dealers', compute='_compute_unallocated', store=True)
    unallocated_payment_collected = fields.Float(
        string='Unallocated Payment', compute='_compute_unallocated', store=True)
    unallocated_complaints_solved = fields.Float(
        string='Unallocated Complaints', compute='_compute_unallocated', store=True)

    notes = fields.Text(string='Notes')

    # ──────────────────────────────────────────────────────────────────────────
    # Compute methods
    # ──────────────────────────────────────────────────────────────────────────

    @api.depends('manager_id', 'period_id')
    def _compute_name(self):
        for rec in self:
            parts = [rec.manager_id.name or '', rec.period_id.name or '']
            rec.name = ' / '.join(p for p in parts if p) or 'New Team Target'

    @api.depends('member_target_ids')
    def _compute_member_count(self):
        for rec in self:
            rec.member_count = len(rec.member_target_ids)

    @api.depends(
        'member_target_ids.target_sales',
        'member_target_ids.target_visits',
        'member_target_ids.target_new_dealers',
        'member_target_ids.target_payment_collected',
        'member_target_ids.target_complaints_solved',
    )
    def _compute_team_totals(self):
        for rec in self:
            members = rec.member_target_ids
            rec.team_allocated_sales = sum(members.mapped('target_sales'))
            rec.team_allocated_visits = sum(members.mapped('target_visits'))
            rec.team_allocated_new_dealers = sum(members.mapped('target_new_dealers'))
            rec.team_allocated_payment_collected = sum(members.mapped('target_payment_collected'))
            rec.team_allocated_complaints_solved = sum(members.mapped('target_complaints_solved'))

    @api.depends(
        'member_target_ids.actual_sales',
        'member_target_ids.actual_visits',
        'member_target_ids.actual_new_dealers',
        'member_target_ids.actual_payment_collected',
        'member_target_ids.actual_complaints_solved',
    )
    def _compute_team_actuals(self):
        for rec in self:
            members = rec.member_target_ids
            rec.team_actual_sales = sum(members.mapped('actual_sales'))
            rec.team_actual_visits = sum(members.mapped('actual_visits'))
            rec.team_actual_new_dealers = sum(members.mapped('actual_new_dealers'))
            rec.team_actual_payment_collected = sum(members.mapped('actual_payment_collected'))
            rec.team_actual_complaints_solved = sum(members.mapped('actual_complaints_solved'))

    @api.depends(
        'assignment_mode',
        'total_target_sales', 'total_target_visits', 'total_target_new_dealers',
        'total_target_payment_collected', 'total_target_complaints_solved',
        'team_allocated_sales', 'team_allocated_visits', 'team_allocated_new_dealers',
        'team_allocated_payment_collected', 'team_allocated_complaints_solved',
        'team_actual_sales', 'team_actual_visits', 'team_actual_new_dealers',
        'team_actual_payment_collected', 'team_actual_complaints_solved',
    )
    def _compute_team_achievement(self):
        for rec in self:
            if rec.assignment_mode == 'distribute':
                base_s = rec.total_target_sales
                base_v = rec.total_target_visits
                base_nd = rec.total_target_new_dealers
                base_pc = rec.total_target_payment_collected
                base_cs = rec.total_target_complaints_solved
            else:
                base_s = rec.team_allocated_sales
                base_v = rec.team_allocated_visits
                base_nd = rec.team_allocated_new_dealers
                base_pc = rec.team_allocated_payment_collected
                base_cs = rec.team_allocated_complaints_solved

            rec.team_achievement_sales = (rec.team_actual_sales / base_s * 100) if base_s else 0.0
            rec.team_achievement_visits = (rec.team_actual_visits / base_v * 100) if base_v else 0.0
            rec.team_achievement_new_dealers = (rec.team_actual_new_dealers / base_nd * 100) if base_nd else 0.0
            rec.team_achievement_payment_collected = (rec.team_actual_payment_collected / base_pc * 100) if base_pc else 0.0
            rec.team_achievement_complaints_solved = (rec.team_actual_complaints_solved / base_cs * 100) if base_cs else 0.0

            achievements = []
            for base, ach in [
                (base_s, rec.team_achievement_sales),
                (base_v, rec.team_achievement_visits),
                (base_nd, rec.team_achievement_new_dealers),
                (base_pc, rec.team_achievement_payment_collected),
                (base_cs, rec.team_achievement_complaints_solved),
            ]:
                if base > 0:
                    achievements.append(ach)
            rec.team_overall_achievement = sum(achievements) / len(achievements) if achievements else 0.0

    @api.depends(
        'assignment_mode',
        'total_target_sales', 'total_target_visits', 'total_target_new_dealers',
        'total_target_payment_collected', 'total_target_complaints_solved',
        'team_allocated_sales', 'team_allocated_visits', 'team_allocated_new_dealers',
        'team_allocated_payment_collected', 'team_allocated_complaints_solved',
    )
    def _compute_unallocated(self):
        for rec in self:
            if rec.assignment_mode == 'distribute':
                rec.unallocated_sales = rec.total_target_sales - rec.team_allocated_sales
                rec.unallocated_visits = rec.total_target_visits - rec.team_allocated_visits
                rec.unallocated_new_dealers = rec.total_target_new_dealers - rec.team_allocated_new_dealers
                rec.unallocated_payment_collected = rec.total_target_payment_collected - rec.team_allocated_payment_collected
                rec.unallocated_complaints_solved = rec.total_target_complaints_solved - rec.team_allocated_complaints_solved
            else:
                rec.unallocated_sales = 0.0
                rec.unallocated_visits = 0.0
                rec.unallocated_new_dealers = 0.0
                rec.unallocated_payment_collected = 0.0
                rec.unallocated_complaints_solved = 0.0

    # ──────────────────────────────────────────────────────────────────────────
    # Action methods
    # ──────────────────────────────────────────────────────────────────────────

    def action_confirm(self):
        self.write({'state': 'confirmed'})
        self.member_target_ids.write({'state': 'confirmed'})

    def action_done(self):
        self.write({'state': 'done'})
        self.member_target_ids.write({'state': 'done'})

    def action_reset_draft(self):
        self.write({'state': 'draft'})
        self.member_target_ids.write({'state': 'draft'})

    def action_distribute_equally(self):
        """Divide total targets equally among existing team members."""
        self.ensure_one()
        if self.assignment_mode != 'distribute':
            raise UserError('Equal distribution is only available in Distribute mode.')
        members = self.member_target_ids
        if not members:
            raise UserError('Add at least one team member before distributing.')

        count = len(members)
        vals = {
            'target_sales': round(self.total_target_sales / count, 2),
            'target_visits': round(self.total_target_visits / count, 2),
            'target_new_dealers': round(self.total_target_new_dealers / count, 2),
            'target_payment_collected': round(self.total_target_payment_collected / count, 2),
            'target_complaints_solved': round(self.total_target_complaints_solved / count, 2),
        }
        members.write(vals)
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': 'Distribution Complete',
                'message': f'Targets distributed equally among {count} member(s).',
                'sticky': False,
                'type': 'success',
            },
        }

    def action_add_member_target(self):
        """Open a form to create a new member target linked to this team target."""
        self.ensure_one()
        return {
            'name': 'Add Member Target',
            'type': 'ir.actions.act_window',
            'res_model': 'kpi.target',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'default_manager_target_id': self.id,
                'default_period_id': self.period_id.id,
                'default_state': 'draft',
            },
        }

    def action_view_member_targets(self):
        """Open the list of member targets for this team."""
        self.ensure_one()
        return {
            'name': f'Member Targets – {self.name}',
            'type': 'ir.actions.act_window',
            'res_model': 'kpi.target',
            'view_mode': 'list,form',
            'domain': [('manager_target_id', '=', self.id)],
            'context': {
                'default_manager_target_id': self.id,
                'default_period_id': self.period_id.id,
            },
        }
