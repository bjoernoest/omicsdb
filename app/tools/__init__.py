from flask import Blueprint

tools_app = Blueprint('tools_app', __name__)
from app.tools import routes
