from odoo import api, fields, models, _
from odoo.exceptions import ValidationError
 
class LearningAssignment(models.Model):
    _name = "sacco.learning.assignment"
    _description = "Learning Assignment"
    _inherit = ["mail.thread", "mail.activity.mixin"]
 
    course_id = fields.Many2one("sacco.learning.course", required=True, ondelete="restrict")
    employee_id = fields.Many2one("hr.employee", ondelete="cascade")
    department_id = fields.Many2one("hr.department")
    assigned_user_id = fields.Many2one("res.users", related="employee_id.user_id", store=True)
    enrolment_ids = fields.One2many("sacco.learning.enrolment", "assignment_id", string="Enrolments")
    assigned_by_id = fields.Many2one("res.users", default=lambda s: s.env.user)
    assigned_date = fields.Date(default=fields.Date.context_today, required=True)
    deadline = fields.Date()
    mandatory = fields.Boolean(default=True)
    state = fields.Selection([
        ("assigned","Assigned"),("in_progress","In Progress"),
        ("completed","Completed"),("cancelled","Cancelled")], default="assigned")
    notes = fields.Text()
 
    @api.constrains("employee_id", "department_id")
    def _check_target(self):
        for r in self:
            if bool(r.employee_id) == bool(r.department_id):
                raise ValidationError(_("Choose exactly one employee or department."))
            if r.employee_id and not r.employee_id.user_id:
                raise ValidationError(_("The selected employee must be linked to a user account."))
 
    def action_create_enrolments(self):
        Enrolment = self.env["sacco.learning.enrolment"]
        for assignment in self:
            if assignment.course_id.state != "published":
                raise ValidationError(_("Publish the course before creating learner enrolments."))
            employees = assignment.employee_id if assignment.employee_id else assignment.department_id.member_ids
            for employee in employees:
                if not employee.user_id:
                    continue
                Enrolment.create_for_user(
                    assignment.course_id,
                    employee.user_id,
                    source="assignment",
                    assignment=assignment,
                )

    def action_start(self): self.write({"state": "in_progress"})
    def action_mark_done(self): self.write({"state": "completed"})
    def action_cancel(self): self.write({"state": "cancelled"})
