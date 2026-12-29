#!/usr/bin/env python3
# -*- coding: utf-8 -*-
from flask import render_template, current_app
from wtforms import StringField, SubmitField
from wtforms.widgets import TextArea

from wtforms.validators import Length, Email


from flask_wtf import FlaskForm as Form


from flask_wtf import FlaskForm
from flask_mail import Message



class bulkSubmitForm(FlaskForm):
    input_field = StringField(
        'Input', widget=TextArea(), validators=[])
    submit = SubmitField('Search')


#class bulkSubmitForm(FlaskForm):
#    input_field = StringField(
#        'Input', widget=TextArea(), validators=[Required()])
#    submit = SubmitField('Search')
