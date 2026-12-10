
from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class LearningQuestion(models.Model):
    _name = "sacco.learning.question"
    _description = "Lesson Question"
    _order = "lesson_id, sequence, id"

    name = fields.Char(
        string="Question",
        required=True
    )

    lesson_id = fields.Many2one(
        "sacco.learning.lesson",
        string="Lesson",
        required=True,
        ondelete="cascade"
    )

    sequence = fields.Integer(
        string="Sequence",
        default=10
    )

    marks = fields.Float(
        string="Marks",
        default=1.0,
        required=True
    )

    option_ids = fields.One2many(
        "sacco.learning.option",
        "question_id",
        string="Answer Options"
    )

    @api.constrains("marks")
    def _check_marks(self):
        for question in self:
            if question.marks <= 0:
                raise ValidationError(
                    _("Marks must be greater than zero.")
                )
