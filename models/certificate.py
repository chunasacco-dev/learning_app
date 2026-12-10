from odoo import api, fields, models, _
from odoo.exceptions import UserError, AccessError
 
class LearningCertificate(models.Model):
    _name = "sacco.learning.certificate"
    _description = "Learning Certificate"
    _inherit = ["mail.thread"]
 
    name = fields.Char(required=True, copy=False, readonly=True, default="New")
    enrolment_id = fields.Many2one("sacco.learning.enrolment", required=True, ondelete="restrict")
    user_id = fields.Many2one(related="enrolment_id.user_id", store=True, index=True)
    employee_id = fields.Many2one(related="enrolment_id.employee_id", store=True)
    course_id = fields.Many2one(related="enrolment_id.course_id", store=True)
    issue_date = fields.Date()
    expiry_date = fields.Date()
    state = fields.Selection([("draft","Draft"),("issued","Issued"),
                              ("revoked","Revoked"),("expired","Expired")], default="draft")
    revoked_reason = fields.Text()
 
    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get("name","New") == "New":
                vals["name"] = self.env["ir.sequence"].next_by_code(
                    "sacco.learning.certificate") or "New"
        return super().create(vals_list)
 
    def action_issue(self):
        for r in self:
            e = r.enrolment_id
            if e.state != "completed" or e.progress_percent < 100:
                raise UserError(_("Course completion is required."))
            if r.course_id.certification_required and not self.env[
                "sacco.learning.attempt"].search_count([
                    ("enrolment_id","=",e.id),("state","=","graded"),("passed","=",True)]):
                raise UserError(_("A passed assessment is required."))
            r.write({"state":"issued","issue_date":fields.Date.context_today(r)})
 
    def action_revoke(self):
        if not self.env.user.has_group("learning_app.group_learning_officer"):
            raise AccessError(_("Only Learning Officers can revoke certificates."))
        self.write({"state":"revoked"})
