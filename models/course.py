from odoo import api, fields, models, _
from odoo.exceptions import UserError, ValidationError
 
class LearningCourse(models.Model):
    _name = "sacco.learning.course"
    _description = "Learning Course"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "name"
    _sql_constraints = [
        ("code_unique", "unique(code)", "Course code must be unique."),
    ]
 
    name = fields.Char(required=True, tracking=True)
    code = fields.Char(required=True, index=True, copy=False, tracking=True)
    category = fields.Selection([
        ("compliance", "Compliance"), ("technical", "Technical"),
        ("professional", "Professional Development"), ("other", "Other")
    ], default="other", required=True, tracking=True)
    summary = fields.Char()
    description = fields.Html()
    objectives = fields.Html()
    trainer_id = fields.Many2one("res.users")
    responsible_id = fields.Many2one("res.users", default=lambda s: s.env.user)
    department_id = fields.Many2one("hr.department")
    audience_department_ids = fields.Many2many("hr.department")
    duration_hours = fields.Float(default=1.0)
    mandatory = fields.Boolean(default=False)
    self_enrolment = fields.Boolean(default=False)
    certification_required = fields.Boolean(default=False)
    prerequisite_course_ids = fields.Many2many(
        "sacco.learning.course", "sacco_course_prereq_rel",
        "course_id", "prerequisite_id")
    lesson_ids = fields.One2many("sacco.learning.lesson", "course_id")
    assignment_ids = fields.One2many("sacco.learning.assignment", "course_id")
    enrolment_ids = fields.One2many("sacco.learning.enrolment", "course_id")
    assessment_ids = fields.One2many("sacco.learning.assessment", "course_id")
    lesson_count = fields.Integer(compute="_compute_counts")
    enrolment_count = fields.Integer(compute="_compute_counts")
    state = fields.Selection([
        ("draft", "Draft"), ("published", "Published"), ("archived", "Archived")
    ], default="draft", required=True, tracking=True)
    active = fields.Boolean(default=True)
 

 
    @api.depends("lesson_ids", "enrolment_ids")
    def _compute_counts(self):
        for r in self:
            r.lesson_count = len(r.lesson_ids)
            r.enrolment_count = len(r.enrolment_ids)
 
    @api.constrains("duration_hours")
    def _check_duration(self):
        for r in self:
            if r.duration_hours <= 0:
                raise ValidationError(_("Duration must be greater than zero."))
 
    def action_publish(self):
        for r in self:
            if not r.lesson_ids:
                raise UserError(_("Add at least one lesson before publishing."))
            r.state = "published"
 
    def action_reset_to_draft(self):
        self.write({"state": "draft"})
 
    def action_archive_course(self):
        self.write({"state": "archived", "active": False})
 
    def action_open_lessons(self):
        self.ensure_one()
        return {"type": "ir.actions.act_window", "name": _("Lessons"),
                "res_model": "sacco.learning.lesson", "view_mode": "tree,form",
                "domain": [("course_id", "=", self.id)],
                "context": {"default_course_id": self.id}}
