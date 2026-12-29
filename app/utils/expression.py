#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Sun Sep 29 08:50:02 2019

@author: oesthans
"""


@data_app.route('/run/dendrogram/<int:tax_id>')
def run_dendrogram(tax_id):
    task_id = str(task_run_multiqc.apply_async([tax_id]))
    # task_run_multiqc(tax_id)
    return task_id
    # return jsonify({}), 202, {'Location': url_for('taskstatus',
    #                                              task_id=task.id)})


@data_app.route('/bulk_expression_plot/')
def bulk_expression_plot():
    return "bulk_expression_plot"
