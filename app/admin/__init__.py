
from flask import Blueprint

admin_app = Blueprint('admin_app', __name__)
from app.admin import routes
