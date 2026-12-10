# -*- coding: utf-8 -*-
# from odoo import http


# class LearningApp(http.Controller):
#     @http.route('/learning_app/learning_app', auth='public')
#     def index(self, **kw):
#         return "Hello, world"

#     @http.route('/learning_app/learning_app/objects', auth='public')
#     def list(self, **kw):
#         return http.request.render('learning_app.listing', {
#             'root': '/learning_app/learning_app',
#             'objects': http.request.env['learning_app.learning_app'].search([]),
#         })

#     @http.route('/learning_app/learning_app/objects/<model("learning_app.learning_app"):obj>', auth='public')
#     def object(self, obj, **kw):
#         return http.request.render('learning_app.object', {
#             'object': obj
#         })
