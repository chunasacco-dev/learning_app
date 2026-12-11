
import json
import random

from odoo import api, fields, models, _
from odoo.exceptions import UserError, AccessError, ValidationError


class LearningAttempt(models.Model):
    _name = "sacco.learning.attempt"
    _description = "Assessment Attempt"
    _inherit = ["mail.thread"]

    assessment_id = fields.Many2one(
        "sacco.learning.assessment",
        required=True,
        ondelete="restrict"
    )
    enrolment_id = fields.Many2one(
        "sacco.learning.enrolment",
        required=True,
        ondelete="cascade"
    )
    user_id = fields.Many2one(
        related="enrolment_id.user_id",
        store=True,
        index=True
    )
    attempt_number = fields.Integer(required=True)
    started_at = fields.Datetime(default=fields.Datetime.now)
    submitted_at = fields.Datetime()
    question_order = fields.Text(readonly=True)
    state = fields.Selection([
        ("in_progress", "In Progress"),
        ("submitted", "Submitted"),
        ("graded", "Graded"),
        ("cancelled", "Cancelled")
    ], default="in_progress")
    score = fields.Float()
    total_marks = fields.Float(
        compute="_compute_total",
        store=True
    )
    percentage = fields.Float(
        compute="_compute_percentage",
        store=True
    )
    passed = fields.Boolean()
    answer_ids = fields.One2many(
        "sacco.learning.answer",
        "attempt_id"
    )

    @api.depends("assessment_id.question_ids.marks")
    def _compute_total(self):
        for rec in self:
            rec.total_marks = sum(
                rec.assessment_id.question_ids.mapped("marks")
            )

    @api.depends("score", "total_marks")
    def _compute_percentage(self):
        for rec in self:
            rec.percentage = (
                rec.score / rec.total_marks * 100.0
                if rec.total_marks else 0.0
            )

    @api.model_create_multi
    def create(self, vals_list):
        if not self.env.user.has_group(
            "learning_app.group_learning_officer"
        ) and not self.env.user.has_group("learning_app.group_learning_manager"):
            for vals in vals_list:
                enrolment = self.env[
                    "sacco.learning.enrolment"
                ].browse(vals.get("enrolment_id")).exists()

                assessment = self.env[
                    "sacco.learning.assessment"
                ].browse(vals.get("assessment_id")).exists()

                if not enrolment or enrolment.user_id != self.env.user:
                    raise AccessError(
                        _("You can only create attempts for your own enrolment.")
                    )

                if (
                    not assessment
                    or assessment.course_id != enrolment.course_id
                    or assessment.state != "active"
                ):
                    raise UserError(
                        _("The selected assessment is unavailable.")
                    )

                if set(vals) - {
                    "assessment_id",
                    "enrolment_id",
                    "attempt_number"
                }:
                    raise AccessError(
                        _("Learners cannot set attempt results or status.")
                    )

                if enrolment.state not in ("enrolled", "in_progress"):
                    raise UserError(_("This enrolment is not active."))

                previous_count = self.search_count([
                    ("assessment_id", "=", assessment.id),
                    ("enrolment_id", "=", enrolment.id),
                    ("state", "!=", "cancelled")
                ])

                if previous_count >= assessment.max_attempts:
                    raise UserError(_("Attempt limit reached."))

                vals["attempt_number"] = previous_count + 1

        return super(LearningAttempt, self).create(vals_list)

    def write(self, vals):
        if not self.env.user.has_group(
            "learning_app.group_learning_officer"
        ) and not self.env.user.has_group("learning_app.group_learning_manager"):
            raise AccessError(
                _("Learners cannot modify attempt results or status directly.")
            )

        return super(LearningAttempt, self).write(vals)

    @api.model
    def start_attempt(self, enrolment, assessment):
        if enrolment.user_id != self.env.user:
            raise AccessError(_("Not your enrolment."))

        if enrolment.state not in ("enrolled", "in_progress"):
            raise UserError(_("This enrolment is not active."))

        if assessment.course_id != enrolment.course_id:
            raise ValidationError(
                _("The assessment does not belong to this course.")
            )

        if assessment.state != "active":
            raise UserError(_("The assessment is not active."))

        if not assessment.question_ids:
            raise UserError(_("This assessment has no questions."))

        attempt = self.create({
            "assessment_id": assessment.id,
            "enrolment_id": enrolment.id,
            "attempt_number": 1
        })
        if assessment.randomise_questions:
            question_ids = assessment.question_ids.ids
            random.SystemRandom().shuffle(question_ids)
            attempt.sudo().write({
                "question_order": json.dumps(question_ids),
            })
        return attempt

    def ordered_questions(self):
        self.ensure_one()
        questions = self.assessment_id.question_ids
        try:
            question_ids = json.loads(self.question_order or "[]")
        except (TypeError, ValueError):
            question_ids = []

        questions_by_id = {question.id: question for question in questions}
        ordered = []
        ordered_ids = set()
        for question_id in question_ids:
            question = questions_by_id.get(question_id)
            if question and question.id not in ordered_ids:
                ordered.append(question)
                ordered_ids.add(question.id)

        ordered.extend(
            question for question in questions
            if question.id not in ordered_ids
        )
        return ordered


    def action_submit(self):
        for rec in self:
            if rec.user_id != self.env.user:
                raise AccessError(_("Not your assessment attempt."))

            if rec.state != "in_progress":
                raise UserError(_("This attempt is no longer open."))

            attempt = rec.sudo()
            super(LearningAttempt, attempt).write({
                "state": "submitted",
                "submitted_at": fields.Datetime.now()
            })

            attempt._grade_attempt()

        return True

    def _grade_attempt(self):
        for rec in self.sudo():
            if rec.state != "submitted":
                raise UserError(_("Only submitted attempts can be graded."))

            score = 0.0
            total_marks = 0.0

            for question in rec.assessment_id.question_ids:
                question = question.sudo()
                total_marks += question.marks

                correct_options = question.option_ids.filtered(
                    lambda option: option.is_correct
                )

                if len(correct_options) != 1:
                    raise UserError(
                        _("Question '%s' must have exactly one correct answer.")
                        % question.name
                    )

                answer = rec.answer_ids.filtered(
                    lambda item: item.question_id.id == question.id
                )

                awarded_marks = 0.0

                if answer and len(answer.selected_option_ids) == 1:
                    selected_option = answer.selected_option_ids[:1]
                    if selected_option.question_id == question:
                        awarded_marks = selected_option.marks
                        # Existing answer options predate per-option marks.
                        if selected_option.is_correct and not awarded_marks:
                            awarded_marks = question.marks
                        score += awarded_marks

                if answer:
                    answer.sudo().write({
                        "awarded_marks": awarded_marks
                    })

            percentage = (
                score / total_marks * 100.0 if total_marks else 0.0
            )


            super(LearningAttempt, rec).write({
                "score": score,
                "passed": percentage >= rec.assessment_id.pass_mark,
                "state": "graded"
            })

        return True

    def action_grade(self):
        if not self.env.user.has_group(
            "learning_app.group_learning_officer"
        ) and not self.env.user.has_group("learning_app.group_learning_manager"):
            raise AccessError(
                _("Only Learning Officers can grade assessments.")
            )

        self._grade_attempt()
        return True
