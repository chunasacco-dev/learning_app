from odoo import api, fields, models, _
from odoo.exceptions import AccessError, ValidationError
 
class LearningProgress(models.Model):
    _name = "sacco.learning.progress"
    _description = "Lesson Progress"
 
    enrolment_id = fields.Many2one("sacco.learning.enrolment", required=True, ondelete="cascade")
    user_id = fields.Many2one(related="enrolment_id.user_id", store=True, index=True)
    lesson_id = fields.Many2one("sacco.learning.lesson", required=True, ondelete="cascade")
    is_completed = fields.Boolean(default=False)
    completed_at = fields.Datetime()
    last_viewed_at = fields.Datetime()

    @api.model_create_multi
    def create(self, vals_list):
        if not self.env.user.has_group("learning_app.group_learning_officer"):
            for vals in vals_list:
                enrolment = self.env["sacco.learning.enrolment"].browse(
                    vals.get("enrolment_id")).exists()
                if not enrolment or enrolment.user_id != self.env.user:
                    raise AccessError(_("You can only create your own lesson progress."))
                if vals.get("is_completed") or vals.get("completed_at"):
                    raise AccessError(_("Use the lesson completion action to complete a lesson."))
        return super().create(vals_list)

    def write(self, vals):
        if not self.env.user.has_group("learning_app.group_learning_officer"):
            if set(vals) - {"last_viewed_at"}:
                raise AccessError(_("Use the lesson completion action to update progress."))
            if any(rec.user_id != self.env.user for rec in self):
                raise AccessError(_("You can only update your own lesson progress."))
        return super().write(vals)
 
  
    @api.constrains("enrolment_id", "lesson_id")
    def _check_lesson_course(self):
        for rec in self:
            if rec.lesson_id.course_id != rec.enrolment_id.course_id:
                raise ValidationError(_("The lesson must belong to the enrolled course."))

    def action_mark_complete(self):
        for r in self:
            if r.user_id != self.env.user and not self.env.user.has_group(
                "learning_app.group_learning_officer"):
                raise AccessError(_("Cannot update another learner's progress."))
            super(LearningProgress, r).write({
                "is_completed": True,
                "completed_at": fields.Datetime.now(),
                "last_viewed_at": fields.Datetime.now(),
            })
            r.enrolment_id.action_recompute_progress()
 
    def action_reset(self):
        if not self.env.user.has_group("learning_app.group_learning_officer"):
            raise AccessError(_("Only Learning Officers can reset learner progress."))
        self.write({"is_completed":False,"completed_at":False})
