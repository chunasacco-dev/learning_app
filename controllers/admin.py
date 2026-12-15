import base64
from urllib.parse import urlsplit

from odoo import http, fields
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.http import request
from werkzeug.exceptions import NotFound
from werkzeug.utils import secure_filename


class SaccoLearningAdmin(http.Controller):

    def _require_learning_manager(self):
        user = request.env.user
        if not (
            user.has_group("learning_app.group_learning_officer")
            or user.has_group("learning_app.group_learning_manager")
        ):
            raise AccessError("You do not have access to Learning Operations.")

    def _route_links(self):
        return {
            "home": "/learning/admin",
            "courses": "/learning/admin/courses",
            "assignments": "/learning/admin/assignments",
            "enrolments": "/learning/admin/enrolments",
            "assessments": "/learning/admin/assessments",
            "questions": "/learning/admin/questions",
            "attempts": "/learning/admin/attempts",
            "certificates": "/learning/admin/certificates",
            "reports": "/learning/admin/reports",
        }

    def _department_scope(self):
        user = request.env.user
        if user.has_group("learning_app.group_learning_officer"):
            return request.env["hr.department"].search([])
        employee = request.env["hr.employee"].search(
            [("user_id", "=", user.id)], limit=1
        )
        return employee.department_id if employee else request.env["hr.department"]

    def _section_record(self, model_name, record_id):
        try:
            record_id = int(record_id)
        except (TypeError, ValueError):
            raise NotFound()
        record = request.env[model_name].browse(record_id).exists()
        if not record:
            raise NotFound()
        return record

    def _form_id(self, form, field_name):
        value = form.get(field_name)
        if not value:
            return False
        try:
            return int(value)
        except (TypeError, ValueError):
            raise ValidationError("Select a valid record.")

    def _form_int(self, form, field_name, default):
        value = form.get(field_name)
        if value in (None, ""):
            return default
        try:
            return int(value)
        except (TypeError, ValueError):
            raise ValidationError("Enter a valid whole number.")

    def _form_float(self, form, field_name, default):
        value = form.get(field_name)
        if value in (None, ""):
            return default
        try:
            return float(value)
        except (TypeError, ValueError):
            raise ValidationError("Enter a valid number.")

    def _form_bool(self, form, field_name):
        return form.get(field_name) in ("1", "on", "true", "yes")

    def _section_context(self, section):
        env = request.env
        if section not in self._route_links():
            raise NotFound()
        if section == "home":
            raise NotFound()

        department_ids = self._department_scope()
        employee_domain = [("user_id", "!=", False)]
        if not env.user.has_group("learning_app.group_learning_officer"):
            employee_domain.append(("department_id", "in", department_ids.ids))
        employees = env["hr.employee"].search(
            employee_domain, order="name", limit=500
        )
        staff_users = employees.mapped("user_id") | env.user

        context = {
            "section": section,
            "current_section": section,
            "admin_user": env.user,
            "is_officer": env.user.has_group(
                "learning_app.group_learning_officer"
            ),
            "route_links": self._route_links(),
            "departments": department_ids,
            "staff_users": staff_users,
            "employees": employees,
            "courses": env["sacco.learning.course"].search(
                [], order="name", limit=500
            ),
            "lessons": env["sacco.learning.lesson"].search(
                [], order="course_id, sequence, name", limit=1000
            ),
            "notice": env.context.get("learning_admin_notice")
                or request.session.pop("learning_admin_notice", False),
        }
        search_term = (request.httprequest.args.get("q") or "").strip()
        if section == "courses":
            domain = ["|", ("name", "ilike", search_term),
                      ("code", "ilike", search_term)] if search_term else []
            context.update({
                "records": env["sacco.learning.course"].search(
                    domain, order="write_date desc, id desc", limit=200
                ),
                "page_title": "Courses & lessons",
                "page_intro": "Build courses, sequence lessons, and publish learning for your staff.",
            })
        elif section == "assignments":
            domain = ["|", ("course_id.name", "ilike", search_term),
                      ("state", "ilike", search_term)] if search_term else []
            context.update({
                "records": env["sacco.learning.assignment"].search(
                    domain, order="id desc", limit=300
                ),
                "page_title": "Assign training",
                "page_intro": "Target a course to an employee or department and follow its status.",
            })
        elif section == "enrolments":
            domain = ["|", ("user_id.name", "ilike", search_term),
                      ("course_id.name", "ilike", search_term)] if search_term else []
            context.update({
                "records": env["sacco.learning.enrolment"].search(
                    domain, order="id desc", limit=500
                ),
                "page_title": "Learners & enrolments",
                "page_intro": "Enrol staff, review course progress, and manage learning status.",
            })
        elif section == "assessments":
            domain = ["|", ("name", "ilike", search_term),
                      ("course_id.name", "ilike", search_term)] if search_term else []
            context.update({
                "records": env["sacco.learning.assessment"].search(
                    domain, order="id desc", limit=300
                ),
                "questions": env["sacco.learning.question"].search(
                    [], order="lesson_id, sequence, id", limit=1000
                ),
                "page_title": "Assessments",
                "page_intro": "Create assessments, choose questions, and control pass criteria.",
            })
        elif section == "questions":
            Course = env["sacco.learning.course"]
            Lesson = env["sacco.learning.lesson"]
            Question = env["sacco.learning.question"]
            selected_course_id = self._form_id(
                request.httprequest.args, "course_id"
            )
            selected_lesson_id = self._form_id(
                request.httprequest.args, "lesson_id"
            )
            selected_lesson = Lesson.browse(selected_lesson_id).exists() if selected_lesson_id else Lesson
            if selected_lesson and selected_course_id and selected_lesson.course_id.id != selected_course_id:
                selected_lesson = Lesson
                selected_lesson_id = False
            if selected_lesson and not selected_course_id:
                selected_course_id = selected_lesson.course_id.id

            all_courses = Course.search([], order="name, id", limit=500)
            all_lessons = Lesson.search([], order="course_id, sequence, name, id", limit=3000)
            all_questions = Question.search([], order="lesson_id, sequence, id", limit=5000)
            question_answer_history = set(
                env["sacco.learning.answer"].sudo().search([
                    ("question_id", "in", all_questions.ids),
                ]).mapped("question_id").ids
            ) if all_questions else set()
            matched_course_ids = set()
            matched_lesson_ids = set()
            matched_question_ids = set()
            if search_term:
                matched_course_ids = set(Course.search([
                    ("name", "ilike", search_term)
                ]).ids)
                matched_lesson_ids = set(Lesson.search([
                    ("name", "ilike", search_term)
                ]).ids)
                matched_question_ids = set(Question.search([
                    ("name", "ilike", search_term)
                ]).ids)

            lessons_by_course = {}
            for lesson in all_lessons:
                lessons_by_course.setdefault(lesson.course_id.id, []).append(lesson)
            questions_by_lesson = {}
            for question in all_questions:
                questions_by_lesson.setdefault(question.lesson_id.id, []).append(question)

            visible_groups = []
            answer_rows = {}
            visible_questions = Question.browse()
            for course in all_courses:
                if selected_course_id and course.id != selected_course_id:
                    continue
                course_lessons = lessons_by_course.get(course.id, [])
                matching_course = course.id in matched_course_ids
                if selected_lesson_id:
                    course_lessons = [
                        lesson for lesson in course_lessons
                        if lesson.id == selected_lesson_id
                    ]
                elif search_term and not matching_course:
                    course_lessons = [
                        lesson for lesson in course_lessons
                        if lesson.id in matched_lesson_ids
                        or any(question.id in matched_question_ids
                               for question in questions_by_lesson.get(lesson.id, []))
                    ]

                lesson_groups = []
                course_question_count = sum(
                    len(questions_by_lesson.get(lesson.id, []))
                    for lesson in lessons_by_course.get(course.id, [])
                )
                for lesson in course_lessons:
                    lesson_questions = Question.browse(
                        [question.id for question in
                         questions_by_lesson.get(lesson.id, [])]
                    )
                    matching_lesson = lesson.id in matched_lesson_ids
                    if search_term and not matching_course and not matching_lesson:
                        lesson_questions = lesson_questions.filtered(
                            lambda question: question.id in matched_question_ids
                        )
                    for question in lesson_questions:
                        visible_questions |= question
                        rows = [{
                            "index": index,
                            "name": option.name,
                            "marks": option.marks,
                            "is_correct": option.is_correct,
                        } for index, option in enumerate(question.option_ids)]
                        while len(rows) < 4:
                            rows.append({"index": len(rows), "name": "",
                                         "marks": 0.0, "is_correct": False})
                        answer_rows[question.id] = rows
                    if search_term and not lesson_questions and not matching_lesson and not matching_course:
                        continue
                    lesson_groups.append({
                        "lesson": lesson,
                        "questions": lesson_questions,
                        "question_count": len(questions_by_lesson.get(lesson.id, [])),
                        "is_open": bool(
                            selected_lesson_id == lesson.id
                            or lesson.id in matched_lesson_ids
                            or any(question.id in matched_question_ids
                                   for question in lesson_questions)
                        ),
                    })

                if search_term and not matching_course and not lesson_groups:
                    continue
                visible_groups.append({
                    "course": course,
                    "lessons": lesson_groups,
                    "lesson_count": len(lessons_by_course.get(course.id, [])),
                    "question_count": course_question_count,
                    "is_open": bool(selected_course_id == course.id or search_term),
                })
            context.update({
                "records": visible_questions,
                "question_groups": visible_groups,
                "question_answer_rows": answer_rows,
                "question_answer_history": question_answer_history,
                "empty_answer_rows": [
                    {"index": index, "name": "", "marks": 1.0 if index == 0 else 0.0,
                     "is_correct": index == 0}
                    for index in range(4)
                ],
                "selected_course_id": selected_course_id or False,
                "selected_lesson_id": selected_lesson_id or False,
                "search_term": search_term,
                "page_title": "Question bank",
                "page_intro": "Browse and manage assessment questions by course and lesson.",
            })
        elif section == "attempts":
            domain = ["|", ("user_id.name", "ilike", search_term),
                      ("assessment_id.name", "ilike", search_term)] if search_term else []
            attempts = env["sacco.learning.attempt"].search(
                domain, order="id desc", limit=500
            )
            graded_attempts = attempts.filtered(
                lambda attempt: attempt.state == "graded"
            )
            attempt_rows = []
            for attempt in attempts:
                answer_rows = []
                for answer in attempt.answer_ids.sorted(
                    key=lambda item: (item.question_id.sequence, item.id)
                ):
                    answer_rows.append({
                        "answer": answer,
                        "question": answer.question_id,
                        "selected_options": answer.selected_option_ids,
                        "correct_options": answer.question_id.option_ids.filtered(
                            "is_correct"
                        ),
                    })
                attempt_rows.append({
                    "attempt": attempt,
                    "answers": answer_rows,
                })
            context.update({
                "records": attempts,
                "attempt_rows": attempt_rows,
                "submitted_attempt_count": len(attempts.filtered(
                    lambda attempt: attempt.state == "submitted"
                )),
                "passed_attempt_count": len(graded_attempts.filtered("passed")),
                "failed_attempt_count": len(graded_attempts.filtered(
                    lambda attempt: not attempt.passed
                )),
                "average_attempt_score": round(
                    sum(graded_attempts.mapped("percentage")) / len(graded_attempts), 1
                ) if graded_attempts else 0,
                "page_title": "Attempts & results",
                "page_intro": "Review each learner response, grade submitted attempts, and track outcomes.",
            })
        elif section == "certificates":
            domain = ["|", "|", ("name", "ilike", search_term),
                      ("user_id.name", "ilike", search_term),
                      ("course_id.name", "ilike", search_term)] if search_term else []
            certificate_model = env["sacco.learning.certificate"]
            eligible_enrolments = env["sacco.learning.enrolment"].search([
                ("state", "=", "completed"),
                ("progress_percent", ">=", 100),
            ], order="id desc", limit=500)
            context.update({
                "records": certificate_model.search(
                    domain, order="id desc", limit=500
                ),
                "eligible_enrolments": eligible_enrolments,
                "eligible_enrolment_count": len(eligible_enrolments),
                "certificate_counts": {
                    state: certificate_model.search_count(
                        domain + [("state", "=", state)]
                    )
                    for state in ("draft", "issued", "revoked", "expired")
                },
                "page_title": "Certificates",
                "page_intro": "Track eligibility, issue completion certificates, and manage their lifecycle.",
            })
        elif section == "reports":
            enrolments = env["sacco.learning.enrolment"].search([])
            department_stats = {}
            course_stats = {}
            today = fields.Date.context_today(env.user)
            for enrolment in enrolments:
                department = enrolment.employee_id.department_id
                dep_name = department.display_name if department else "Unassigned"
                dep_row = department_stats.setdefault(
                    dep_name, {"name": dep_name, "total": 0, "completed": 0,
                               "progress": 0.0, "in_progress": 0}
                )
                dep_row["total"] += 1
                dep_row["completed"] += enrolment.state == "completed"
                dep_row["progress"] += enrolment.progress_percent
                dep_row["in_progress"] += enrolment.state == "in_progress"
                course = enrolment.course_id
                course_row = course_stats.setdefault(
                    course.id, {"name": course.display_name, "total": 0,
                                "completed": 0, "progress": 0.0,
                                "in_progress": 0}
                )
                course_row["total"] += 1
                course_row["completed"] += enrolment.state == "completed"
                course_row["progress"] += enrolment.progress_percent
                course_row["in_progress"] += enrolment.state == "in_progress"
            completed_enrolments = enrolments.filtered(
                lambda item: item.state == "completed"
            )
            active_enrolments = enrolments.filtered(
                lambda item: item.state in ("enrolled", "in_progress")
            )
            overdue_enrolments = active_enrolments.filtered(
                lambda item: item.deadline and item.deadline < today
            )
            attempts = env["sacco.learning.attempt"].search([])
            graded_attempts = attempts.filtered(
                lambda item: item.state == "graded"
            )
            passed_attempts = graded_attempts.filtered("passed")
            context.update({
                "department_stats": [
                    dict(
                        row,
                        average=round(row["progress"] / row["total"]),
                        completion_rate=round(row["completed"] / row["total"] * 100),
                    )
                    for row in sorted(department_stats.values(),
                                      key=lambda item: item["total"], reverse=True)
                ],
                "course_stats": [
                    dict(
                        row,
                        average=round(row["progress"] / row["total"]),
                        completion_rate=round(row["completed"] / row["total"] * 100),
                    )
                    for row in sorted(course_stats.values(),
                                      key=lambda item: item["total"], reverse=True)
                ],
                "enrolment_count": len(enrolments),
                "learner_count": len(set(enrolments.mapped("user_id").ids)),
                "completed_count": len(completed_enrolments),
                "in_progress_count": len(active_enrolments.filtered(
                    lambda item: item.state == "in_progress"
                )),
                "overdue_enrolment_count": len(overdue_enrolments),
                "completion_rate": round(
                    len(completed_enrolments) / len(enrolments) * 100
                ) if enrolments else 0,
                "average_progress": round(
                    sum(enrolments.mapped("progress_percent")) / len(enrolments)
                ) if enrolments else 0,
                "graded_attempt_count": len(graded_attempts),
                "assessment_pass_rate": round(
                    len(passed_attempts) / len(graded_attempts) * 100
                ) if graded_attempts else 0,
                "page_title": "Reports & insights",
                "page_intro": "Monitor participation, completion, overdue training, and assessment outcomes across the organization.",
            })
        return context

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

        route_links = self._route_links()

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
            "action_links": route_links,
        })

    @http.route(
        "/learning/admin/<string:section>",
        type="http", auth="user", website=True
    )
    def learning_admin_section(self, section, **kw):
        self._require_learning_manager()
        return request.render(
            "learning_app.admin_workspace_page",
            self._section_context(section),
        )

    @http.route(
        "/learning/admin/<string:section>/save",
        type="http", auth="user", methods=["POST"], website=True
    )
    def learning_admin_save(self, section, **post):
        self._require_learning_manager()
        if section not in self._route_links() or section == "home":
            raise NotFound()

        form = request.httprequest.form
        env = request.env
        record_id = form.get("record_id")
        operation = form.get("operation", "save")
        if section == "questions" and (
            form.get("question_form") == "save_bundle"
            or "answer_name" in form
        ):
            operation = "save_bundle"
        try:
            with env.cr.savepoint():
                if section == "courses":
                    self._save_course(form, record_id, operation)
                elif section == "assignments":
                    self._save_assignment(form, record_id, operation)
                elif section == "enrolments":
                    self._save_enrolment(form, record_id, operation)
                elif section == "assessments":
                    self._save_assessment(form, record_id, operation)
                elif section == "questions":
                    self._save_question(form, record_id, operation)
                elif section == "attempts":
                    self._save_attempt(form, record_id, operation)
                elif section == "certificates":
                    self._save_certificate(form, record_id, operation)
                elif section == "reports":
                    raise AccessError("Reports are read-only.")
            request.session["learning_admin_notice"] = "Changes saved successfully."
        except (AccessError, UserError, ValidationError) as error:
            request.session["learning_admin_notice"] = str(error)
        if section == "questions":
            course_id = form.get("course_id")
            lesson_id = form.get("lesson_id")
            query = []
            if course_id and course_id.isdigit():
                query.append("course_id=%s" % course_id)
            if lesson_id and lesson_id.isdigit():
                query.append("lesson_id=%s" % lesson_id)
            suffix = ("?" + "&".join(query)) if query else ""
            return request.redirect("/learning/admin/questions%s" % suffix)
        return request.redirect("/learning/admin/%s" % section)

    def _save_course(self, form, record_id, operation):
        model = request.env["sacco.learning.course"]
        if operation in ("add_lesson", "update_lesson", "toggle_lesson"):
            course = self._section_record(model._name, record_id)
            if operation == "add_lesson":
                lesson_vals = self._lesson_values(form, course.id)
                self._add_uploads(lesson_vals)
                request.env["sacco.learning.lesson"].create(lesson_vals)
            else:
                lesson = self._section_record(
                    "sacco.learning.lesson", form.get("lesson_id")
                )
                if lesson.course_id != course:
                    raise AccessError("That lesson does not belong to this course.")
                if operation == "toggle_lesson":
                    lesson.write({"active": not lesson.active})
                else:
                    lesson_vals = self._lesson_values(form, course.id)
                    self._add_uploads(lesson_vals)
                    lesson.write(lesson_vals)
            return
        if operation in ("publish", "draft", "archive"):
            course = self._section_record(model._name, record_id)
            if operation == "publish":
                course.action_publish()
            elif operation == "draft":
                course.action_reset_to_draft()
            else:
                course.action_archive_course()
            return
        vals = {
            "name": form.get("name", "").strip(),
            "code": form.get("code", "").strip(),
            "category": form.get("category") or "other",
            "summary": form.get("summary", "").strip(),
            "description": form.get("description") or False,
            "objectives": form.get("objectives") or False,
            "duration_hours": self._form_float(form, "duration_hours", 1),
            "mandatory": self._form_bool(form, "mandatory"),
            "self_enrolment": self._form_bool(form, "self_enrolment"),
            "certification_required": self._form_bool(
                form, "certification_required"
            ),
            "trainer_id": self._form_id(form, "trainer_id") or False,
            "responsible_id": self._form_id(form, "responsible_id")
                or request.env.user.id,
            "prerequisite_course_ids": [(6, 0, [
                self._parse_record_id(item)
                for item in form.getlist("prerequisite_course_ids")
            ])],
            "department_id": self._form_id(form, "department_id") or False,
            "audience_department_ids": [(6, 0, [
                self._parse_record_id(item)
                for item in form.getlist("audience_department_ids")
            ])],
        }
        if not request.env.user.has_group("learning_app.group_learning_officer"):
            allowed_departments = self._department_scope()
            department_id = vals["department_id"]
            audience_ids = vals["audience_department_ids"][0][2]
            if department_id not in allowed_departments.ids and not set(
                audience_ids
            ).intersection(allowed_departments.ids):
                raise AccessError(
                    "A department manager must assign the course to their department."
                )
        if record_id:
            self._section_record(model._name, record_id).write(vals)
        else:
            model.create(vals)

    def _lesson_values(self, form, course_id):
        url_fields = ("video_url", "link_url", "resource_url")
        urls = {}
        for field_name in url_fields:
            value = (form.get(field_name) or "").strip()
            if value:
                parsed = urlsplit(value)
                if parsed.scheme.lower() not in ("http", "https") or not parsed.netloc:
                    raise ValidationError("Lesson links must use a valid http or https URL.")
                urls[field_name] = value
            else:
                urls[field_name] = False
        return {
            "course_id": course_id,
            "name": (form.get("lesson_name") or "").strip(),
            "content_type": form.get("content_type") or "text",
            "content_html": form.get("content_html") or False,
            **urls,
            "duration_minutes": self._form_float(form, "duration_minutes", 10),
            "sequence": self._form_int(form, "sequence", 10),
            "mandatory": self._form_bool(form, "lesson_mandatory"),
        }

    def _add_uploads(self, vals):
        video = request.httprequest.files.get("video_file")
        resource = request.httprequest.files.get("resource_file")
        form = request.httprequest.form
        if form.get("remove_video"):
            vals.update({"video_file": False, "video_filename": False})
        elif video and video.filename:
            filename = secure_filename(video.filename)
            content = video.stream.read(100 * 1024 * 1024 + 1)
            if len(content) > 100 * 1024 * 1024:
                raise ValidationError("Video uploads must be 100 MB or smaller.")
            if not filename:
                raise ValidationError("The uploaded video filename is invalid.")
            vals["video_file"] = base64.b64encode(content)
            vals["video_filename"] = filename
        if form.get("remove_resource"):
            vals.update({"resource_file": False, "resource_filename": False})
        elif resource and resource.filename:
            filename = secure_filename(resource.filename)
            content = resource.stream.read(25 * 1024 * 1024 + 1)
            if len(content) > 25 * 1024 * 1024:
                raise ValidationError("Learning resources must be 25 MB or smaller.")
            if not filename:
                raise ValidationError("The uploaded resource filename is invalid.")
            vals["resource_file"] = base64.b64encode(content)
            vals["resource_filename"] = filename

    def _save_assignment(self, form, record_id, operation):
        model = request.env["sacco.learning.assignment"]
        assignment = self._section_record(model._name, record_id) if record_id else model
        if operation == "generate":
            assignment.action_create_enrolments()
            return
        if operation == "cancel":
            assignment.action_cancel()
            return
        if operation == "start":
            assignment.action_start()
            return
        if operation == "complete":
            assignment.action_mark_done()
            return
        mode = form.get("target_mode")
        vals = {
            "course_id": self._form_id(form, "course_id"),
            "employee_id": self._form_id(form, "employee_id") if mode == "employee" else False,
            "department_id": self._form_id(form, "department_id") if mode == "department" else False,
            "deadline": form.get("deadline") or False,
            "mandatory": self._form_bool(form, "mandatory"),
            "notes": form.get("notes") or False,
        }
        if record_id:
            assignment.write(vals)
        else:
            model.create(vals)

    def _save_enrolment(self, form, record_id, operation):
        if operation in ("withdraw", "restore"):
            enrolment = self._section_record(
                "sacco.learning.enrolment", record_id
            )
            enrolment.write({"state": "withdrawn" if operation == "withdraw" else "enrolled"})
            return
        employee = self._section_record(
            "hr.employee", self._form_id(form, "employee_id")
        )
        course = self._section_record(
            "sacco.learning.course", self._form_id(form, "course_id")
        )
        enrolment = request.env["sacco.learning.enrolment"].create_for_user(
            course, employee.user_id, source="admin"
        )
        if form.get("deadline"):
            enrolment.write({"deadline": form.get("deadline")})

    def _save_assessment(self, form, record_id, operation):
        model = request.env["sacco.learning.assessment"]
        assessment = self._section_record(model._name, record_id) if record_id else model
        if operation == "activate":
            assessment.action_activate()
            return
        if operation == "close":
            assessment.action_close()
            return
        vals = {
            "name": form.get("name", "").strip(),
            "course_id": self._form_id(form, "course_id"),
            "lesson_id": self._form_id(form, "lesson_id") or False,
            "pass_mark": self._form_float(form, "pass_mark", 70),
            "max_attempts": self._form_int(form, "max_attempts", 3),
            "time_limit_minutes": self._form_int(form, "time_limit_minutes", 0),
            "randomise_questions": self._form_bool(form, "randomise_questions"),
            "question_ids": [(6, 0, [
                self._parse_record_id(item)
                for item in form.getlist("question_ids")
            ])],
        }
        if record_id:
            assessment.write(vals)
        else:
            model.create(vals)

    def _save_question(self, form, record_id, operation):
        # If browser form recovery submits the adjacent destructive button's
        # operation along with the editor fields, treat the complete answer
        # payload as the user's explicit save action.
        if operation == "delete_question" and form.getlist("answer_name"):
            operation = "save_bundle"
        if operation == "delete_question":
            question = self._section_record(
                "sacco.learning.question", record_id
            )
            saved_answers = request.env["sacco.learning.answer"].sudo().search_count([
                ("question_id", "=", question.id),
            ])
            if saved_answers:
                raise UserError(
                    "This question has saved learner answers and cannot be deleted. "
                    "Edit the question instead so assessment history is preserved."
                )
            question.unlink()
            return
        if operation == "save_bundle":
            question_model = request.env["sacco.learning.question"]
            vals = {
                "name": (form.get("name") or "").strip(),
                "lesson_id": self._form_id(form, "lesson_id"),
                "marks": self._form_float(form, "marks", 1),
                "sequence": self._form_int(form, "sequence", 10),
            }
            lesson = self._section_record("sacco.learning.lesson", vals["lesson_id"])
            if self._form_id(form, "course_id") != lesson.course_id.id:
                raise ValidationError("Choose a lesson that belongs to the selected course.")
            names = form.getlist("answer_name")
            marks_values = form.getlist("answer_marks")
            if len(names) != len(marks_values):
                raise ValidationError("Each answer row needs a marks value.")
            populated = [
                (index, name.strip(), self._form_float_value(marks_values[index]))
                for index, name in enumerate(names) if name.strip()
            ]
            if len(populated) < 2:
                raise ValidationError("Add at least two answer options.")
            try:
                correct_index = int(form.get("correct_answer_index", "-1"))
            except (TypeError, ValueError):
                raise ValidationError("Select the correct answer.")
            if correct_index not in [row[0] for row in populated]:
                raise ValidationError("Select one of the populated answers as correct.")
            if any(mark < 0 or mark > vals["marks"] for _, _, mark in populated):
                raise ValidationError(
                    "Answer marks must be between zero and the question marks."
                )
            question = (
                self._section_record(question_model._name, record_id)
                if record_id else question_model.browse()
            )
            if record_id:
                question.write(vals)
            else:
                question = question_model.create(vals)
            existing = question.option_ids.sorted(
                key=lambda option: (option.sequence, option.id)
            )
            # Clear correctness first so the single-correct-answer constraint
            # remains valid while the answer rows are updated together.
            existing.filtered("is_correct").write({"is_correct": False})
            for input_index, answer_name, answer_marks in populated:
                option_vals = {
                    "question_id": question.id,
                    "name": answer_name,
                    "marks": answer_marks,
                    "sequence": (input_index + 1) * 10,
                    "is_correct": input_index == correct_index,
                }
                if input_index < len(existing):
                    existing[input_index].write(option_vals)
                else:
                    request.env["sacco.learning.option"].create(option_vals)
            return
        if operation in ("add_option", "update_option", "delete_option"):
            option = self._section_record(
                "sacco.learning.option", form.get("option_id")
            ) if operation != "add_option" else request.env["sacco.learning.option"]
            if operation == "delete_option":
                option.unlink()
            else:
                vals = {
                    "question_id": self._form_id(form, "question_id"),
                    "name": (form.get("option_name") or "").strip(),
                    "sequence": self._form_int(form, "sequence", 10),
                    "marks": self._form_float(form, "option_marks", 0),
                    "is_correct": self._form_bool(form, "is_correct"),
                }
                if operation == "add_option":
                    request.env["sacco.learning.option"].create(vals)
                else:
                    option.write(vals)
            return
        model = request.env["sacco.learning.question"]
        vals = {
            "name": (form.get("name") or "").strip(),
            "lesson_id": self._form_id(form, "lesson_id"),
            "marks": self._form_float(form, "marks", 1),
            "sequence": self._form_int(form, "sequence", 10),
        }
        if record_id:
            self._section_record(model._name, record_id).write(vals)
        else:
            model.create(vals)

    def _form_float_value(self, value):
        try:
            return float(value or 0)
        except (TypeError, ValueError):
            raise ValidationError("Enter a valid answer mark.")

    def _parse_record_id(self, value):
        try:
            return int(value)
        except (TypeError, ValueError):
            raise ValidationError("Select a valid record.")

    def _save_attempt(self, form, record_id, operation):
        attempt = self._section_record(
            "sacco.learning.attempt", record_id
        )
        if operation == "grade":
            attempt.action_grade()
        else:
            raise ValidationError("Unsupported attempt action.")

    def _save_certificate(self, form, record_id, operation):
        model = request.env["sacco.learning.certificate"]
        if operation == "create":
            enrolment = self._section_record(
                "sacco.learning.enrolment", self._form_id(form, "enrolment_id")
            )
            model.create({
                "enrolment_id": enrolment.id,
                "expiry_date": form.get("expiry_date") or False,
            })
            return
        certificate = self._section_record(model._name, record_id)
        if operation == "issue":
            certificate.action_issue()
        elif operation == "revoke":
            certificate.write({"revoked_reason": form.get("revoked_reason") or False})
            certificate.action_revoke()
        else:
            raise ValidationError("Unsupported certificate action.")
