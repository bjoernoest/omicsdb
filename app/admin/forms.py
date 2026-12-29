# -*- coding: utf-8 -*-
from flask import render_template, current_app
from flask_wtf import FlaskForm
from wtforms import StringField, PasswordField, BooleanField, SubmitField
from wtforms.validators import ValidationError, DataRequired, Email, EqualTo


class CreateProject(FlaskForm):
    ProjectName = StringField('Username', validators=[DataRequired()])
    ProjectDescription = StringField('Password', validators=[DataRequired()])
    submit = SubmitField('Create')
