#!/usr/bin/env python3
# -*- coding: utf-8 -*-
from flask import Blueprint

data_app = Blueprint('data_app', __name__)
from app.data import routes
