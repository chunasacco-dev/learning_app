from odoo import http, fields
from odoo.exceptions import AccessError
from odoo.http import request


class SaccoLearningAdmin(http.Controller):

    def _require_learning_manager(self):
        user = request.env.user
        if not (
            user.has_group("learning_app.group_learning_officer")
            or user.has_group("learning_app.group_learning_manager")
        ):
            raise AccessError("You do not have access to Learning Operations.")

    def _backend_action_url(self, external_id):
        action = request.env.ref(
            "learning_app.%s" % external_id,
            raise_if_not_found=False,
        )
        return "/web#action=%s" % action.id if action else "/web"

    @http.route(
        ["/learning/admin", "/my/learning/admin"],
        type="http", auth="user", website=True
    )
    def learning_admin_dashboard(self, **kw):
        self._require_learning_manager()
        env = request.env

        Course = env["sacco.learning.course"]
        Assignment = env["sacco.learning.assignment"]
        Enrolment = env["sacco.learning.enrolment"]
        Assessment = env["sacco.learning.assessment"]
        Attempt = env["sacco.learning.attempt"]
        Certificate = env["sacco.learning.certificate"]

        courses = Course.search([], order="write_date desc, id desc")
        assignments = Assignment.search([], order="id desc")
        enrolments = Enrolment.search([], order="id desc")
        assessments = Assessment.search([], order="id desc")
        attempts = Attempt.search([], order="id desc")
        certificates = Certificate.search([], order="id desc")

        completed = enrolments.filtered(lambda item: item.state == "completed")
        average_progress = (
            sum(enrolments.mapped("progress_percent")) / len(enrolments)
            if enrolments else 0.0
        )
        active_courses = courses.filtered(
            lambda item: item.state == "published" and item.active
        )
        overdue_assignments = assignments.filtered(
            lambda item: item.deadline
            and item.deadline < fields.Date.today()
            and item.state not in ("completed", "cancelled")
        )

        department_totals = {}
        for enrolment in enrolments:
            department = enrolment.employee_id.department_id
            label = department.display_name if department else "Unassigned"
            row = department_totals.setdefault(
                label, {"name": label, "count": 0, "progress": 0.0}
            )
            row["count"] += 1
            row["progress"] += enrolment.progress_percent
        departments = sorted(
            [
                {
                    "name": row["name"],
                    "count": row["count"],
                    "progress": row["progress"] / row["count"],
                }
                for row in department_totals.values()
            ],
            key=lambda row: row["count"],
            reverse=True,
        )[:5]

        action_links = {
            "courses": self._backend_action_url("action_courses"),
            "lessons": self._backend_action_url("action_lessons"),
            "assignments": self._backend_action_url("action_assignments"),
            "enrolments": self._backend_action_url("action_enrolments"),
            "assessments": self._backend_action_url("action_assessments"),
            "questions": self._backend_action_url("action_questions"),
            "attempts": self._backend_action_url("action_attempts"),
            "progress": self._backend_action_url("action_progress"),
            "certificates": self._backend_action_url("action_certificates"),
            "reports": self._backend_action_url("action_enrolment_reports"),
        }

        return request.render("learning_app.admin_dashboard", {
            "admin_user": env.user,
            "is_officer": env.user.has_group(
                "learning_app.group_learning_officer"
            ),
            "course_count": len(courses),
            "active_course_count": len(active_courses),
            "enrolment_count": len(enrolments),
            "completed_count": len(completed),
            "average_progress": round(average_progress),
            "assignment_count": len(assignments),
            "overdue_count": len(overdue_assignments),
            "assessment_count": len(assessments),
            "attempt_count": len(attempts),
            "certificate_count": len(certificates),
            "certificates": certificates[:5],
            "recent_courses": courses[:5],
            "recent_assignments": assignments[:5],
            "recent_enrolments": enrolments[:7],
            "departments": departments,
            "action_links": action_links,
        })
