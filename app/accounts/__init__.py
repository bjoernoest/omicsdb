#!/usr/bin/env python3
# -*- coding: utf-8 -*-
from flask import Blueprint

accounts_app = Blueprint('accounts_app', __name__)
from app.accounts import routes
