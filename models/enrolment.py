from odoo import api, fields, models, _
from odoo.exceptions import AccessError, UserError, ValidationError
 
class LearningEnrolment(models.Model):
    _name = "sacco.learning.enrolment"
    _description = "Learning Enrolment"
    #_inherit = ["mail.thread"]
    #_inherit = ["mail.thread", "mail.activity.mixin"]
 
    user_id = fields.Many2one("res.users", required=True, index=True, ondelete="cascade")
    employee_id = fields.Many2one("hr.employee", required=True, ondelete="cascade")
    course_id = fields.Many2one("sacco.learning.course", required=True, ondelete="restrict", index=True)
    source = fields.Selection([("self","Self"),("assignment","Assignment"),("admin","Admin")],
                              default="admin", required=True)
    assignment_id = fields.Many2one("sacco.learning.assignment", ondelete="set null")
    enrolment_date = fields.Date(default=fields.Date.context_today)
    deadline = fields.Date()
    state = fields.Selection([("enrolled","Enrolled"),("in_progress","In Progress"),
                              ("completed","Completed"),("withdrawn","Withdrawn")],
                             default="enrolled")
    progress_percent = fields.Float(compute="_compute_progress", store=True)
    completed_date = fields.Date()
    progress_ids = fields.One2many("sacco.learning.progress", "enrolment_id")
 
    @api.depends("progress_ids.is_completed", "course_id.lesson_ids.mandatory")
    def _compute_progress(self):
        for r in self:
            lessons = r.course_id.lesson_ids.filtered("mandatory")
            if not lessons:
                lessons = r.course_id.lesson_ids
            done_ids = set(r.progress_ids.filtered("is_completed").mapped("lesson_id").ids)
            r.progress_percent = (len(done_ids.intersection(lessons.ids)) / len(lessons) * 100.0) if lessons else 0.0
 
    @api.constrains("employee_id", "user_id")
    def _check_employee_user(self):
        for r in self:
            if not r.employee_id.user_id or r.employee_id.user_id != r.user_id:
                raise ValidationError(_("The enrolment user must match the employee's linked user account."))
 
    @api.model_create_multi
    def create(self, vals_list):
        # Superuser operations are trusted; ordinary learners must satisfy
        # the self-enrolment rules below. Learning Officers may enrol others.
        if (
            not self.env.su
            and not self.env.user.has_group("learning_app.group_learning_officer")
        ):
            for vals in vals_list:
                if vals.get("user_id") != self.env.user.id or vals.get("source") != "self":
                    raise UserError(_("Learners may only create their own self-enrolments."))
                course = self.env["sacco.learning.course"].browse(vals.get("course_id")).exists()
                if not course or course.state != "published" or not course.self_enrolment:
                    raise UserError(_("This course is not available for self-enrolment."))
                employee = self.env["hr.employee"].sudo().browse(
                    vals.get("employee_id")
                ).exists()
                if not employee or employee.user_id.id != self.env.user.id:
                    raise UserError(_("The enrolment must use your linked employee record."))
                if course.audience_department_ids and employee.department_id not in course.audience_department_ids:
                    raise UserError(_("This course is not available to your department."))
                for prerequisite in course.prerequisite_course_ids:
                    if not self.search_count([
                            ("course_id", "=", prerequisite.id),
                            ("user_id", "=", self.env.user.id),
                            ("state", "=", "completed")]):
                        raise UserError(_("Complete prerequisite course '%s' first.") % prerequisite.name)
        return super().create(vals_list)

    @api.model
    def create_for_user(self, course, user, source="admin", assignment=False):
        """Create an enrolment after checking who is requesting it."""
        if source not in ("self", "admin", "assignment"):
            raise ValidationError(_("Invalid enrolment source."))

        if course.state != "published":
            raise UserError(_("Course is not published."))

        if source == "self":
            if user != self.env.user:
                raise AccessError(_("You can only enrol yourself."))
        elif (
            not self.env.su
            and not self.env.user.has_group("learning_app.group_learning_officer")
        ):
            raise AccessError(
                _("Only Learning Officers can create enrolments for other users.")
            )

        old = self.search([
            ("course_id", "=", course.id),
            ("user_id", "=", user.id),
        ], limit=1)
        if old:
            return old

        employee = self.env["hr.employee"].sudo().search([
            ("user_id", "=", user.id)
        ], limit=1)
        if not employee:
            raise UserError(_("User must be linked to an employee."))

        if course.audience_department_ids and (
            employee.department_id not in course.audience_department_ids
        ):
            raise UserError(_("This course is not available to your department."))

        for prerequisite in course.prerequisite_course_ids:
            completed = self.search_count([
                ("course_id", "=", prerequisite.id),
                ("user_id", "=", user.id),
                ("state", "=", "completed"),
            ])
            if not completed:
                raise UserError(
                    _("Complete prerequisite course '%s' first.")
                    % prerequisite.name
                )

        # Do not sudo this create: the create() override must still enforce
        # self-enrolment eligibility for learner-initiated enrolments.
        return self.create({
            "course_id": course.id,
            "user_id": user.id,
            "employee_id": employee.id,
            "source": source,
            "assignment_id": assignment.id if assignment else False,
        })
 
    def action_withdraw(self): self.write({"state":"withdrawn"})

    def action_recompute_progress(self):
        if (
            not self.env.su
            and not self.env.user.has_group("learning_app.group_learning_officer")
            and any(r.user_id != self.env.user for r in self)
        ):
            raise AccessError(_("You can only recompute your own enrolment progress."))

        for enrolment in self.sudo():
            enrolment._compute_progress()
            if enrolment.progress_percent >= 100 and enrolment.course_id.lesson_ids:
                enrolment.write({
                    "state": "completed",
                    "completed_date": fields.Date.context_today(enrolment),
                })
            elif enrolment.progress_percent > 0:
                enrolment.write({"state": "in_progress"})

class ResUsers(models.Model):
    _inherit = "res.users"

    learning_enrolled_course_ids = fields.Many2many(
        "sacco.learning.course",
        compute="_compute_learning_enrolled_course_ids"
    )

    def _compute_learning_enrolled_course_ids(self):
        for user in self:
            enrolments = self.env[
                "sacco.learning.enrolment"
            ].sudo().search([
                ("user_id", "=", user.id),
                ("state", "in", ("enrolled", "in_progress"))
            ])
            user.learning_enrolled_course_ids = (
                enrolments.mapped("course_id")
            )