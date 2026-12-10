from odoo import api, fields, models, _
from odoo.exceptions import ValidationError
 
class LearningAssessment(models.Model):
    _name = "sacco.learning.assessment"
    _description = "Learning Assessment"
    #_inherit = ["mail.thread"]
 
    name = fields.Char(required=True)
    course_id = fields.Many2one("sacco.learning.course", required=True, ondelete="cascade")
    lesson_id = fields.Many2one("sacco.learning.lesson", ondelete="set null")
   # question_ids = fields.One2many("sacco.learning.question", "assessment_id")
    question_ids = fields.Many2many(
        "sacco.learning.question",
        "sacco_assessment_question_rel",
        "assessment_id",
        "question_id",
        string="Questions"
    )
    pass_mark = fields.Float(default=70, required=True)
    max_attempts = fields.Integer(default=3)
    time_limit_minutes = fields.Integer(default=0)
    randomise_questions = fields.Boolean(default=False)
    state = fields.Selection([("draft","Draft"),("active","Active"),("closed","Closed")],
                             default="draft")
    attempt_ids = fields.One2many("sacco.learning.attempt", "assessment_id")
 
    @api.constrains("course_id", "lesson_id", "question_ids")
    def _check_question_course(self):
        for rec in self:
            if rec.lesson_id and rec.lesson_id.course_id != rec.course_id:
                raise ValidationError(_("The assessment lesson must belong to its course."))
            if any(question.lesson_id.course_id != rec.course_id for question in rec.question_ids):
                raise ValidationError(_("All selected questions must belong to the assessment course."))

    @api.constrains("pass_mark","max_attempts","time_limit_minutes")
    def _check_policy(self):
        for r in self:
            if not 0 <= r.pass_mark <= 100 or r.max_attempts < 1 or r.time_limit_minutes < 0:
                raise ValidationError(_("Invalid assessment policy."))
 
    def action_activate(self):
        for rec in self:
            if not rec.question_ids:
                raise ValidationError(_("Add questions before activation."))

            for question in rec.question_ids:
                correct_options = question.option_ids.filtered(
                    lambda option: option.is_correct
                )

                if len(correct_options) != 1:
                    raise ValidationError(
                        _("Each question must have exactly one correct answer: %s")
                        % question.name
                    )

            rec.state = "active"
    def action_close(self):
        self.write({"state": "closed"})
