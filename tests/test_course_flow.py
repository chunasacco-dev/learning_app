from odoo.tests.common import TransactionCase
from odoo.exceptions import UserError
 
class TestLearningFlow(TransactionCase):
    def setUp(self):
        super().setUp()
        self.course = self.env["sacco.learning.course"].create({
            "name":"Test Course","code":"TEST-001","duration_hours":1})
        self.lesson = self.env["sacco.learning.lesson"].create({
            "name":"Introduction","course_id":self.course.id,
            "content_type":"text","content_html":"<p>Test</p>"})
 
    def test_publish_requires_lesson(self):
        empty = self.env["sacco.learning.course"].create({
            "name":"Empty","code":"EMPTY-001"})
        with self.assertRaises(UserError):
            empty.action_publish()
 
    def test_publish_with_lesson(self):
        self.course.action_publish()
        self.assertEqual(self.course.state,"published")
 
    def test_duplicate_course_code(self):
        with self.assertRaises(Exception):
            self.env["sacco.learning.course"].create({
                "name":"Duplicate","code":"TEST-001"})
