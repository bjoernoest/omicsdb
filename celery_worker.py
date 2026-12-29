import os
from app import celery, create_app


#app = create_app(os.getenv('FLASK_CONFIG') or 'base')
app = create_app('base')
app.app_context().push()
