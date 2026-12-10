from odoo.exceptions import AccessError
from odoo.tests.common import TransactionCase


class TestLearningSecurity(TransactionCase):
    def setUp(self):
        super().setUp()
        learner_group = self.env.ref("learning_app.group_learning_user")
        officer_group = self.env.ref("learning_app.group_learning_officer")
        manager_group = self.env.ref("learning_app.group_learning_manager")

        self.fixture_officer = self.env["res.users"].create({
            "name": "Security Test Officer",
            "login": "security-test-officer",
            "groups_id": [(6, 0, [officer_group.id])],
        })
        self.department_a = self.env["hr.department"].create({
            "name": "Security Department A",
        })
        self.department_b = self.env["hr.department"].create({
            "name": "Security Department B",
        })
        self.department_manager = self.env["res.users"].create({
            "name": "Security Department Manager",
            "login": "security-department-manager",
            "groups_id": [(6, 0, [manager_group.id])],
        })
        self.env["hr.employee"].create({
            "name": "Security Department Manager",
            "user_id": self.department_manager.id,
            "department_id": self.department_a.id,
        })

        self.learner_a = self.env["res.users"].create({
            "name": "Security Learner A",
            "login": "security-learner-a",
            "groups_id": [(6, 0, [learner_group.id])],
        })
        self.learner_b = self.env["res.users"].create({
            "name": "Security Learner B",
            "login": "security-learner-b",
            "groups_id": [(6, 0, [learner_group.id])],
        })
        employee_a = self.env["hr.employee"].create({
            "name": "Security Learner A",
            "user_id": self.learner_a.id,
            "department_id": self.department_a.id,
        })
        employee_b = self.env["hr.employee"].create({
            "name": "Security Learner B",
            "user_id": self.learner_b.id,
            "department_id": self.department_b.id,
        })

        self.course_a = self.env["sacco.learning.course"].create({
            "name": "Security Test Course",
            "code": "SEC-ISOLATION",
            "state": "published",
            "department_id": self.department_a.id,
        })
        self.course_b = self.env["sacco.learning.course"].create({
            "name": "Security Test Course B",
            "code": "SEC-ISOLATION-B",
            "state": "published",
            "department_id": self.department_b.id,
        })
        lesson = self.env["sacco.learning.lesson"].create({
            "name": "Security Test Lesson",
            "course_id": self.course_a.id,
            "content_type": "text",
            "content_html": "<p>Security test</p>",
        })
        enrolment_model = self.env["sacco.learning.enrolment"]
        self.enrolment_a = enrolment_model.create({
            "user_id": self.learner_a.id,
            "employee_id": employee_a.id,
            "course_id": self.course_a.id,
        })
        self.enrolment_b = enrolment_model.create({
            "user_id": self.learner_b.id,
            "employee_id": employee_b.id,
            "course_id": self.course_a.id,
        })

        progress_model = self.env["sacco.learning.progress"].with_user(
            self.fixture_officer
        )
        self.progress_a = progress_model.create({
            "enrolment_id": self.enrolment_a.id,
            "lesson_id": lesson.id,
        })
        self.progress_b = progress_model.create({
            "enrolment_id": self.enrolment_b.id,
            "lesson_id": lesson.id,
        })

        question = self.env["sacco.learning.question"].create({
            "name": "Security test question",
            "lesson_id": lesson.id,
        })
        option = self.env["sacco.learning.option"].create({
            "question_id": question.id,
            "name": "Security test option",
        })
        self.question = question
        self.assessment = self.env["sacco.learning.assessment"].create({
            "name": "Security Test Assessment",
            "course_id": self.course_a.id,
            "question_ids": [(6, 0, [question.id])],
            "state": "active",
        })
        attempt_model = self.env["sacco.learning.attempt"].with_user(
            self.fixture_officer
        )
        self.attempt_a = attempt_model.create({
            "assessment_id": self.assessment.id,
            "enrolment_id": self.enrolment_a.id,
            "attempt_number": 1,
        })
        self.attempt_b = attempt_model.create({
            "assessment_id": self.assessment.id,
            "enrolment_id": self.enrolment_b.id,
            "attempt_number": 1,
        })
        answer_model = self.env["sacco.learning.answer"].with_user(
            self.fixture_officer
        )
        self.answer_a = answer_model.create({
            "attempt_id": self.attempt_a.id,
            "question_id": question.id,
            "selected_option_ids": [(6, 0, [option.id])],
        })
        self.answer_b = answer_model.create({
            "attempt_id": self.attempt_b.id,
            "question_id": question.id,
            "selected_option_ids": [(6, 0, [option.id])],
        })

        certificate_model = self.env["sacco.learning.certificate"]
        self.certificate_a = certificate_model.create({
            "enrolment_id": self.enrolment_a.id,
        })
        self.certificate_b = certificate_model.create({
            "enrolment_id": self.enrolment_b.id,
        })

    def test_learner_group_exists(self):
        self.assertTrue(self.env.ref("learning_app.group_learning_user"))

    def test_learners_cannot_read_each_others_records(self):
        protected_records = [
            ("sacco.learning.enrolment", self.enrolment_a, self.enrolment_b),
            ("sacco.learning.progress", self.progress_a, self.progress_b),
            ("sacco.learning.attempt", self.attempt_a, self.attempt_b),
            ("sacco.learning.answer", self.answer_a, self.answer_b),
            ("sacco.learning.certificate", self.certificate_a, self.certificate_b),
        ]

        for model_name, learner_a_record, learner_b_record in protected_records:
            with self.subTest(model=model_name, learner="A"):
                model_a = self.env[model_name].with_user(self.learner_a)
                visible_ids = model_a.search([]).ids
                self.assertIn(learner_a_record.id, visible_ids)
                self.assertNotIn(learner_b_record.id, visible_ids)
                with self.assertRaises(AccessError):
                    model_a.browse(learner_b_record.id).check_access_rule("read")

            with self.subTest(model=model_name, learner="B"):
                model_b = self.env[model_name].with_user(self.learner_b)
                visible_ids = model_b.search([]).ids
                self.assertIn(learner_b_record.id, visible_ids)
                self.assertNotIn(learner_a_record.id, visible_ids)
                with self.assertRaises(AccessError):
                    model_b.browse(learner_a_record.id).check_access_rule("read")

    def test_learners_cannot_modify_or_forge_other_records(self):
        learner_env = self.env(user=self.learner_a)

        with self.assertRaises(AccessError):
            learner_env["sacco.learning.progress"].browse(
                self.progress_a.id
            ).write({"is_completed": True})

        with self.assertRaises(AccessError):
            learner_env["sacco.learning.attempt"].browse(
                self.attempt_a.id
            ).write({"score": 100, "passed": True, "state": "graded"})

        with self.assertRaises(AccessError):
            learner_env["sacco.learning.answer"].browse(
                self.answer_a.id
            ).write({"awarded_marks": 1})

        with self.assertRaises(AccessError):
            learner_env["sacco.learning.progress"].create({
                "enrolment_id": self.enrolment_b.id,
                "lesson_id": self.progress_b.lesson_id.id,
            })

        with self.assertRaises(AccessError):
            learner_env["sacco.learning.attempt"].create({
                "assessment_id": self.assessment.id,
                "enrolment_id": self.enrolment_b.id,
                "attempt_number": 1,
            })

        with self.assertRaises(AccessError):
            learner_env["sacco.learning.answer"].create({
                "attempt_id": self.attempt_b.id,
                "question_id": self.question.id,
            })

        with self.assertRaises(AccessError):
            learner_env["sacco.learning.attempt"].create({
                "assessment_id": self.assessment.id,
                "enrolment_id": self.enrolment_a.id,
                "attempt_number": 1,
                "score": 100,
                "passed": True,
            })

    def test_officer_is_organization_wide_and_manager_is_department_scoped(self):
        self.assertTrue(
            self.department_manager.has_group(
                "learning_app.group_learning_manager"
            )
        )
        self.assertFalse(
            self.department_manager.has_group(
                "learning_app.group_learning_officer"
            ),
            "Department Managers must not inherit Learning Officer access.",
        )

        enrolment_model = self.env["sacco.learning.enrolment"]
        learner_enrolment_ids = [self.enrolment_a.id, self.enrolment_b.id]

        officer_visible_ids = enrolment_model.with_user(
            self.fixture_officer
        ).search([("id", "in", learner_enrolment_ids)]).ids
        self.assertEqual(set(officer_visible_ids), set(learner_enrolment_ids))

        manager_visible_ids = enrolment_model.with_user(
            self.department_manager
        ).search([("id", "in", learner_enrolment_ids)]).ids
        self.assertIn(self.enrolment_a.id, manager_visible_ids)
        self.assertNotIn(self.enrolment_b.id, manager_visible_ids)

        course_model = self.env["sacco.learning.course"]
        officer_course_ids = course_model.with_user(
            self.fixture_officer
        ).search([("id", "in", [self.course_a.id, self.course_b.id])]).ids
        self.assertEqual(
            set(officer_course_ids), {self.course_a.id, self.course_b.id}
        )

        manager_course_ids = course_model.with_user(
            self.department_manager
        ).search([("id", "in", [self.course_a.id, self.course_b.id])]).ids
        self.assertIn(self.course_a.id, manager_course_ids)
        self.assertNotIn(self.course_b.id, manager_course_ids)
