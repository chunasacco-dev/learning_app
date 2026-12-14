from werkzeug.exceptions import NotFound

from odoo import http, fields
from odoo.exceptions import UserError, AccessError
from odoo.http import request


class SaccoLearningPortal(http.Controller):

    @http.route("/", type="http", auth="public", website=True)
    def learning_public_home(self, **kw):
        user = request.env.user
        if user.has_group("learning_app.group_learning_officer") or user.has_group(
            "learning_app.group_learning_manager"
        ):
            return request.redirect("/learning/admin")
        if user.has_group("learning_app.group_learning_user"):
            return request.redirect("/my/learning")
        featured_courses = request.env[
            "sacco.learning.course"
        ].sudo().search([
            ("state", "=", "published"),
            ("active", "=", True),
        ], order="write_date desc, id desc", limit=3)
        return request.render("learning_app.portal_public_home", {
            "featured_courses": featured_courses,
            "is_authenticated": bool(request.session.uid),
        })

    @http.route("/admin/login", type="http", auth="public", website=True)
    def learning_admin_login(self, **kw):
        user = request.env.user
        has_admin_role = (
            user.has_group("learning_app.group_learning_officer")
            or user.has_group("learning_app.group_learning_manager")
        )
        if has_admin_role:
            return request.redirect("/learning/admin")
        return request.render("learning_app.portal_admin_login", {
            "is_authenticated": bool(request.session.uid),
        })

    @http.route("/admin/login/check", type="http", auth="user", website=True)
    def learning_admin_login_check(self, **kw):
        user = request.env.user
        if user.has_group("learning_app.group_learning_officer") or user.has_group(
            "learning_app.group_learning_manager"
        ):
            return request.redirect("/learning/admin")
        return request.redirect("/admin/login?denied=1")

    def _require_learner(self):
        if not request.env.user.has_group("learning_app.group_learning_user"):
            raise AccessError("You do not have access to the learning portal.")

    def _published_course(self, course_id):
        course = request.env["sacco.learning.course"].browse(course_id).exists()
        if not course or course.state != "published":
            raise NotFound()
        return course

    def _published_lesson(self, lesson_id):
        lesson = request.env["sacco.learning.lesson"].browse(lesson_id).exists()
        if not lesson or not lesson.active:
            raise NotFound()
        return lesson

    def _my_enrolment(self, course):
        return request.env["sacco.learning.enrolment"].search([
            ("course_id", "=", course.id),
            ("user_id", "=", request.env.user.id),
            ("state", "!=", "withdrawn"),
        ], limit=1)

    def _my_progress(self, enrolment, lesson):
        progress = request.env["sacco.learning.progress"].search([
            ("enrolment_id", "=", enrolment.id),
            ("lesson_id", "=", lesson.id),
        ], limit=1)
        if not progress:
            progress = request.env["sacco.learning.progress"].create({
                "enrolment_id": enrolment.id,
                "lesson_id": lesson.id,
            })
        return progress


    @http.route("/my/learning", type="http", auth="user", website=True)
    def learning_home(self, **kw):
        self._require_learner()

        enrolments = request.env["sacco.learning.enrolment"].search([
            ("user_id", "=", request.env.user.id),
            ("state", "!=", "withdrawn"),
        ])

        completed_count = len(
            enrolments.filtered(lambda e: e.state == "completed")
        )
        active_enrolments = enrolments.filtered(
            lambda e: e.state in ("enrolled", "in_progress")
        )

        average_progress = (
            sum(enrolments.mapped("progress_percent")) / len(enrolments)
            if enrolments else 0.0
        )

        return request.render("learning_app.portal_learning_home", {
            "enrolments": enrolments,
            "enrolment_count": len(enrolments),
            "completed_count": completed_count,
            "active_enrolments": active_enrolments,
            "active_count": len(active_enrolments),
            "average_progress": average_progress,
            "learner_name": request.env.user.name,
        })


    @http.route("/my/learning/courses", type="http", auth="user", website=True)
    def course_catalogue(self, **kw):
        self._require_learner()
        courses = request.env["sacco.learning.course"].search([
            ("state", "=", "published"),
        ])
        enrolments = request.env["sacco.learning.enrolment"].search([
            ("user_id", "=", request.env.user.id),
            ("course_id", "in", courses.ids),
            ("state", "!=", "withdrawn"),
        ])
        enrolments_by_course = {
            enrolment.course_id.id: enrolment
            for enrolment in enrolments
        }
        return request.render("learning_app.portal_learning_catalogue",
                              {
                                  "courses": courses,
                                  "enrolments_by_course": enrolments_by_course,
                              })

    @http.route("/my/learning/course/<int:course_id>", type="http",
                auth="user", website=True)
    def course_detail(self, course_id, **kw):
        self._require_learner()
        course = self._published_course(course_id)
        enrolment = self._my_enrolment(course)
        progress_by_lesson = {
            progress.lesson_id.id: progress
            for progress in enrolment.progress_ids
        } if enrolment else {}
        return request.render("learning_app.portal_course_detail", {
            "course": course,
            "enrolment": enrolment,
            "progress_by_lesson": progress_by_lesson,
        })
    

    def _active_assessment(self, assessment_id):
        assessment = request.env[
            "sacco.learning.assessment"
        ].browse(assessment_id).exists()

        if (
            not assessment
            or assessment.state != "active"
            or assessment.course_id.state != "published"
        ):
            raise NotFound()

        enrolment = self._my_enrolment(assessment.course_id)

        if not enrolment or enrolment.state not in (
            "enrolled", "in_progress"
        ):
            raise NotFound()

        return assessment, enrolment

    @http.route(
        "/my/learning/assessment/<int:assessment_id>",
        type="http", auth="user", website=True
    )
    def assessment_detail(self, assessment_id, **kw):
        self._require_learner()
        assessment, enrolment = self._active_assessment(assessment_id)

        attempt = request.env["sacco.learning.attempt"].search([
            ("assessment_id", "=", assessment.id),
            ("enrolment_id", "=", enrolment.id),
            ("state", "=", "in_progress"),
        ], limit=1)

        attempts_used = request.env[
            "sacco.learning.attempt"
        ].search_count([
            ("assessment_id", "=", assessment.id),
            ("enrolment_id", "=", enrolment.id),
            ("state", "!=", "cancelled"),
        ])

        return request.render(
            "learning_app.portal_assessment_detail", {
                "assessment": assessment,
                "attempt": attempt,
                "attempts_used": attempts_used,
                "max_attempts": assessment.max_attempts,
            }
        )

    @http.route(
        "/my/learning/assessment/<int:assessment_id>/start",
        type="http", auth="user", methods=["POST"], website=True
    )
    def assessment_start(self, assessment_id, **kw):
        self._require_learner()
        assessment, enrolment = self._active_assessment(assessment_id)

        attempt = request.env[
            "sacco.learning.attempt"
        ].search([
            ("assessment_id", "=", assessment.id),
            ("enrolment_id", "=", enrolment.id),
            ("state", "=", "in_progress"),
        ], limit=1)

        if not attempt:
            attempt = request.env[
                "sacco.learning.attempt"
            ].start_attempt(enrolment, assessment)

        return request.redirect(
            "/my/learning/attempt/%s" % attempt.id
        )

    @http.route(
        "/my/learning/attempt/<int:attempt_id>",
        type="http", auth="user", website=True
    )
    def assessment_attempt(self, attempt_id, **kw):
        self._require_learner()

        attempt = request.env[
            "sacco.learning.attempt"
        ].browse(attempt_id).exists()

        if (
            not attempt
            or attempt.user_id != request.env.user
            or attempt.state != "in_progress"
        ):
            raise NotFound()

        assessment, enrolment = self._active_assessment(
            attempt.assessment_id.id
        )

        if attempt.enrolment_id != enrolment:
            raise NotFound()

        return request.render(
            "learning_app.portal_assessment_attempt", {
                "attempt": attempt,
                "assessment": assessment,
                "questions": attempt.ordered_questions(),
            }
        )

    @http.route(
        "/my/learning/attempt/<int:attempt_id>/submit",
        type="http", auth="user", methods=["POST"], website=True
    )
    def assessment_submit(self, attempt_id, **post):
        self._require_learner()

        attempt = request.env[
            "sacco.learning.attempt"
        ].browse(attempt_id).exists()

        if (
            not attempt
            or attempt.user_id != request.env.user
            or attempt.state != "in_progress"
        ):
            raise NotFound()

        assessment, enrolment = self._active_assessment(
            attempt.assessment_id.id
        )

        if attempt.enrolment_id != enrolment:
            raise NotFound()

        Answer = request.env["sacco.learning.answer"]
        Option = request.env["sacco.learning.option"]

        for question in assessment.question_ids:
            value = post.get("question_%s" % question.id)
            option_ids = []

            if value:
                try:
                    option_id = int(value)
                except (TypeError, ValueError):
                    raise UserError("Invalid answer submitted.")

                option = Option.browse(option_id).exists()

                if not option or option.question_id != question:
                    raise UserError("Invalid answer option.")

                option_ids = [(6, 0, [option.id])]

            Answer.create({
                "attempt_id": attempt.id,
                "question_id": question.id,
                "selected_option_ids": option_ids,
            })

        attempt.action_submit()

        return request.redirect(
            "/my/learning/attempt/%s/result" % attempt.id
        )

    @http.route(
        "/my/learning/attempt/<int:attempt_id>/result",
        type="http", auth="user", website=True
    )
    def assessment_result(self, attempt_id, **kw):
        self._require_learner()

        attempt = request.env[
            "sacco.learning.attempt"
        ].browse(attempt_id).exists()

        if (
            not attempt
            or attempt.user_id != request.env.user
            or attempt.state not in ("submitted", "graded")
        ):
            raise NotFound()

        return request.render(
            "learning_app.portal_assessment_result", {
                "attempt": attempt,
            }
        )


    @http.route("/my/learning/course/<int:course_id>/enrol", type="http",
                auth="user", methods=["POST"], website=True)
    def course_enrol(self, course_id, **kw):
        self._require_learner()
        course = self._published_course(course_id)
        if not course.self_enrolment:
            raise NotFound()
        request.env["sacco.learning.enrolment"].create_for_user(
            course, request.env.user, source="self")
        return request.redirect("/my/learning/course/%s" % course.id)

    @http.route("/my/learning/lesson/<int:lesson_id>", type="http",
                auth="user", website=True)
    def lesson_viewer(self, lesson_id, **kw):
        self._require_learner()
        lesson = self._published_lesson(lesson_id)
        course = self._published_course(lesson.course_id.id)
        enrolment = self._my_enrolment(course)
        if not enrolment:
            return request.redirect("/my/learning/course/%s" % course.id)
        progress = self._my_progress(enrolment, lesson)
        progress.write({"last_viewed_at": fields.Datetime.now()})
        lessons = lesson.course_id.lesson_ids.filtered("active")
        lesson_ids = lessons.ids
        lesson_number = lesson_ids.index(lesson.id) + 1
        previous_lesson = lessons[lesson_number - 2] if lesson_number > 1 else False
        next_lesson = lessons[lesson_number] if lesson_number < len(lessons) else False
        return request.render("learning_app.portal_lesson_viewer", {
            "lesson": lesson,
            "course": course,
            "enrolment": enrolment,
            "progress": progress,
            "lesson_number": lesson_number,
            "lesson_count": len(lessons),
            "previous_lesson": previous_lesson,
            "next_lesson": next_lesson,
        })

    @http.route("/my/learning/lesson/<int:lesson_id>/complete", type="http",
                auth="user", methods=["POST"], website=True)
    def lesson_complete(self, lesson_id, **kw):
        self._require_learner()
        lesson = self._published_lesson(lesson_id)
        course = self._published_course(lesson.course_id.id)
        enrolment = self._my_enrolment(course)
        if not enrolment:
            return request.redirect("/my/learning/course/%s" % course.id)
        self._my_progress(enrolment, lesson).action_mark_complete()
        return request.redirect("/my/learning/lesson/%s" % lesson.id)

    @http.route("/my/learning/lesson/<int:lesson_id>/video", type="http",
                auth="user", website=True)
    def lesson_video(self, lesson_id, **kw):
        self._require_learner()
        lesson = self._published_lesson(lesson_id)
        enrolment = self._my_enrolment(lesson.course_id)
        if (
            not enrolment
            or lesson.content_type != "video_internal"
            or not lesson.video_file
        ):
            raise NotFound()
        import base64
        content = base64.b64decode(lesson.video_file)
        filename = lesson.video_filename or "lesson-video.mp4"
        return request.make_response(content, headers=[
            ("Content-Type", "video/mp4"),
            ("Content-Disposition", 'inline; filename="%s"' % filename.replace('"', '')),
            ("Content-Length", str(len(content))),
        ])

    @http.route("/my/learning/lesson/<int:lesson_id>/resource", type="http",
                auth="user", website=True)
    def lesson_resource(self, lesson_id, **kw):
        self._require_learner()
        lesson = self._published_lesson(lesson_id)
        enrolment = self._my_enrolment(lesson.course_id)
        if not enrolment or not lesson.resource_file:
            raise NotFound()
        import base64
        content = base64.b64decode(lesson.resource_file)
        filename = lesson.resource_filename or "learning-resource"
        return request.make_response(content, headers=[
            ("Content-Type", "application/octet-stream"),
            ("Content-Disposition", 'attachment; filename="%s"' % filename.replace('"', '')),
            ("Content-Length", str(len(content))),
        ])

    @http.route("/my/learning/certificates", type="http",
                auth="user", website=True)
    def my_certificates(self, **kw):
        self._require_learner()
        certificates = request.env["sacco.learning.certificate"].search([
            ("user_id", "=", request.env.user.id),
            ("state", "in", ("issued", "expired")),
        ], order="issue_date desc, id desc")
        return request.render("learning_app.portal_certificates", {
            "certificates": certificates,
        })
