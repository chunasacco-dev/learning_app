
from odoo import api, fields, models, _
from odoo.exceptions import AccessError, ValidationError


class LearningAnswer(models.Model):
    _name = "sacco.learning.answer"
    _description = "Assessment Answer"

    attempt_id = fields.Many2one(
        "sacco.learning.attempt",
        required=True,
        ondelete="cascade",
        index=True
    )
    user_id = fields.Many2one(
        related="attempt_id.user_id",
        store=True,
        index=True
    )
    question_id = fields.Many2one(
        "sacco.learning.question",
        required=True,
        ondelete="restrict"
    )
    selected_option_ids = fields.Many2many(
        "sacco.learning.option"
    )
    text_answer = fields.Text()
    awarded_marks = fields.Float(default=0)

    @api.constrains(
        "selected_option_ids",
        "question_id",
        "attempt_id"
    )
    def _check_answer_consistency(self):
        for rec in self:
            if any(
                option.question_id != rec.question_id
                for option in rec.selected_option_ids
            ):
                raise ValidationError(
                    _("Selected options do not belong to this question.")
                )

            if len(rec.selected_option_ids) > 1:
                raise ValidationError(
                    _("Only one option can be selected per question.")
                )

            if (
                rec.question_id
                not in rec.attempt_id.assessment_id.question_ids
            ):
                raise ValidationError(
                    _("The question is not part of this assessment.")
                )

    @api.model_create_multi
    def create(self, vals_list):
        if not self.env.user.has_group(
            "learning_app.group_learning_officer"
        ):
            for vals in vals_list:
                attempt = self.env[
                    "sacco.learning.attempt"
                ].browse(vals.get("attempt_id")).exists()

                question = self.env[
                    "sacco.learning.question"
                ].browse(vals.get("question_id")).exists()

                if not attempt or attempt.user_id != self.env.user:
                    raise AccessError(
                        _("You can only answer your own assessment attempt.")
                    )

                if attempt.state != "in_progress":
                    raise AccessError(
                        _("This assessment attempt is no longer open.")
                    )

                if not question or question not in (
                    attempt.assessment_id.question_ids
                ):
                    raise ValidationError(
                        _("Invalid assessment question.")
                    )

                if vals.get("awarded_marks", 0):
                    raise AccessError(
                        _("Learners cannot award marks.")
                    )

                existing = self.search_count([
                    ("attempt_id", "=", attempt.id),
                    ("question_id", "=", question.id)
                ])

                if existing:
                    raise ValidationError(
                        _("An answer already exists for this question.")
                    )

        return super(LearningAnswer, self).create(vals_list)

    def write(self, vals):
        if (
            not self.env.su
            and not self.env.user.has_group(
                "learning_app.group_learning_officer"
            )
        ):
            raise AccessError(
                _("Learners cannot modify submitted answer records directly.")
            )

        return super(LearningAnswer, self).write(vals)
    def unlink(self):
        if not self.env.user.has_group(
            "learning_app.group_learning_officer"
        ):
            raise AccessError(
                _("Learners cannot delete assessment answers.")
            )

        return super(LearningAnswer, self).unlink()
