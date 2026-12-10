from odoo import api, fields, models, _
from odoo.exceptions import ValidationError
 
class LearningLesson(models.Model):
    _name = "sacco.learning.lesson"
    _description = "Learning Lesson"
    _order = "course_id, sequence, id"
 
    name = fields.Char(required=True)
    course_id = fields.Many2one("sacco.learning.course", required=True,
                                ondelete="cascade", index=True)
    sequence = fields.Integer(default=10)
    content_type = fields.Selection([
        ("text", "Text"), ("video_internal", "Internal Video"),
        ("video_external", "External Video"), ("document", "Document"),
        ("link", "External Link")], default="text", required=True)
    
    question_ids = fields.One2many(
        "sacco.learning.question",
        "lesson_id",
        string="Questions"
    )

    content_html = fields.Html()
    video_url = fields.Char()
    link_url = fields.Char(string="External Link URL")
    video_file = fields.Binary(attachment=True)
    video_filename = fields.Char()
    resource_file = fields.Binary(attachment=True)
    resource_filename = fields.Char()
    resource_url = fields.Char()
    duration_minutes = fields.Float(default=10)
    mandatory = fields.Boolean(default=True)
    active = fields.Boolean(default=True)
 
    @api.constrains("content_type", "content_html", "video_url",
                    "video_file", "resource_file", "resource_url", "link_url")
    def _check_content(self):
        for r in self:
            if r.content_type == "text" and not r.content_html:
                raise ValidationError(_("Text lessons require content."))
            if r.content_type == "video_external" and not r.video_url:
                raise ValidationError(_("External video requires a URL."))
            if r.content_type == "video_internal" and not r.video_file:
                raise ValidationError(_("Internal video requires an upload."))
            if r.content_type == "document" and not (r.resource_file or r.resource_url):
                raise ValidationError(_("Document lessons require a file or URL."))
            if r.content_type == "link" and not r.link_url:
                raise ValidationError(_("External link lessons require a URL."))
