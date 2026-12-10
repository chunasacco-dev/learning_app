
from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class LearningOption(models.Model):
    _name = "sacco.learning.option"
    _description = "Question Answer Option"
    _order = "sequence, id"

    question_id = fields.Many2one(
        "sacco.learning.question",
        string="Question",
        required=True,
        ondelete="cascade"
    )

    name = fields.Char(
        string="Answer",
        required=True
    )

    sequence = fields.Integer(
        string="Sequence",
        default=10
    )

    is_correct = fields.Boolean(
        string="Correct Answer",
        default=False,
        groups="learning_app.group_learning_officer",
    )

    @api.constrains("question_id", "is_correct")
    def _check_single_correct_answer(self):
        for option in self:
            if option.is_correct:
                other_correct = self.search([
                    ("question_id", "=", option.question_id.id),
                    ("is_correct", "=", True),
                    ("id", "!=", option.id)
                ], limit=1)

                if other_correct:
                    raise ValidationError(
                        _("Only one correct answer is allowed per question.")
                    )
