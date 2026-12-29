from flask import Blueprint

userdata_app = Blueprint('userdata_app', __name__)
from app.userdata import routes
