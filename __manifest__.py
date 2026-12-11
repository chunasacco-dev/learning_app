# -*- coding: utf-8 -*-
{
    'name': "SACCO Learning",

    'summary': """
       Learning about the system""",

    'description': """
        Long description of module's purpose
    """,

    'author': "CHUNA Sacco",
    'website': "http://www.chunasacco.co.ke",

    # Categories can be used to filter modules in modules listing
    # Check https://github.com/odoo/odoo/blob/15.0/odoo/addons/base/data/ir_module_category_data.xml
    # for the full list
    'category': 'Human Resources/Training',
    'version': '15.0.1.0',
    "license": "LGPL-3",

    # any module necessary for this one to work correctly
    'depends': ['base','mail','hr','website','portal'],

    # # always loaded
    # 'data': [
    #     # 'security/ir.model.access.csv',
    #     'views/views.xml',
    #     'views/templates.xml',
    # ],

    "assets": {
        "web.assets_frontend": [
            "learning_app/static/src/css/portal.css",
            "learning_app/static/src/js/admin_questions.js",
        ],
    },

    "data": [
        "security/learning_groups.xml", 
        "security/ir.model.access.csv",
        "security/learning_rules.xml", 
        "data/sequences.xml",
        "data/scheduled_actions.xml", 
        "views/course_views.xml",
        "views/lesson_views.xml", 
        "views/assignment_views.xml",
        "views/assessment_views.xml",
        "views/enrolment_views.xml",
        "views/attempt_views.xml",
        "views/progress_views.xml",
        "views/question_views.xml",
        "views/certificate_views.xml",
        "reports/certificate_report.xml",
        "views/menu.xml",
        "views/portal_templates.xml",
        "views/admin_dashboard.xml",
        "views/admin_workspace.xml",
        ],

    # only loaded in demonstration mode
    'demo': [
        'demo/demo.xml',
    ],
    "application": True,
    "installable": True
}
