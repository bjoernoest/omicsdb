#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import config
from celery import Celery
from flask_admin import Admin, BaseView, expose
from flask_admin.contrib.sqla import ModelView
from flask_debugtoolbar import DebugToolbarExtension
from flask_security import Security, SQLAlchemyUserDatastore, UserMixin, RoleMixin, login_required, current_user

from flask_sqlalchemy import SQLAlchemy
from flask_caching import Cache
from flask_mail import Mail
from flask import Flask, render_template, request, flash, abort
from flask_cors import CORS
import os
from flask_migrate import Migrate
import jinja2
import sentry_sdk
from sentry_sdk.integrations.flask import FlaskIntegration


from app.flask_blast import BlastThread

import logging
log = logging.getLogger(__name__)


basedir = os.path.abspath(os.path.dirname(__file__))

celery = Celery(__name__, broker=os.environ.get('CELERY_BROKER_URL', 'redis://localhost:6379/0'))

db = SQLAlchemy()
blast_thread = BlastThread()
mail = Mail()
cache = Cache(config={'CACHE_TYPE': 'SimpleCache'})

toolbar = DebugToolbarExtension()
######
API_HOST = 'default-host'
DB_SERVER = 'default-db-server'


config = {
    "base": "config.BaseConfig",
    "plants": "config.plantsConfig",
    "mammals": "config.mammalsConfig",
    "pathogens": "config.pathogensConfig",
    "settings_test": "config.DevelopmentConfig",
    "settings": "config.DevelopmentConfig"
}


def create_app(subdomain="settings_test"):
    app = Flask(__name__)
    from .models import db, User, Role, expressioninfo, genelist
    app.config.from_object(config[subdomain])
    if not app.config.get('ENABLE_PLATFORM'):
        # Login is off: the salt is only needed to hash passwords.
        if not app.config.get('SECURITY_PASSWORD_SALT'):
            app.config['SECURITY_PASSWORD_SALT'] = app.config.get('SECRET_KEY')
    required = ('SECRET_KEY', 'SECURITY_PASSWORD_SALT')
    for key in required:
        if not app.config.get(key):
            raise RuntimeError('%s is not set. Define it in the environment or .env.' % key)
    log.debug("%s", config[subdomain])
    log.debug("%s", app.config["DEBUG_TB_ENABLED"])
    log.debug("%s", app.config["DEBUG"])

    app.jinja_env.cache = {}
    migrate = Migrate(app, db)
    from app.neo4j_db import close_sessions
    app.teardown_appcontext(close_sessions)
    if os.environ.get('TRUST_PROXY'):
        from werkzeug.middleware.proxy_fix import ProxyFix
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)
    CORS(app)
    cache.init_app(app)
    db.init_app(app)
    toolbar.init_app(app)
    mail.init_app(app)

    BLAST_ENABLED = app.config['BLAST_ENABLED']

    # Enable BLAST
    if BLAST_ENABLED:
        blast_thread.init_app(app)

        from app.controllers.blast import blast
        app.register_blueprint(blast, url_prefix='/blast')

    from app.controllers.help import help
    app.register_blueprint(help, url_prefix='/help')

    user_datastore = SQLAlchemyUserDatastore(db, User, Role)
    security = Security(app, user_datastore)

    app.config['SECURITY_REGISTERABLE'] = False


    if os.environ.get('SENTRY_DSN'):
        sentry_sdk.init(dsn=os.environ['SENTRY_DSN'],
                        integrations=[FlaskIntegration()])

    app.config["subdomain"] = subdomain


    from app.data import data_app
    app.register_blueprint(data_app)
    app.register_blueprint(data_app, url_prefix='/data', name="data")

    from app.errors import bp as errors_bp
    app.register_blueprint(errors_bp)

    from app.api import api_app
    app.register_blueprint(api_app, url_prefix='/api')

    from app.main import main_app
    app.register_blueprint(main_app)  # All main information

    from app.tools import tools_app
    app.register_blueprint(tools_app, url_prefix='/tools')

    from app.userdata import userdata_app
    app.register_blueprint(userdata_app, url_prefix='/eln')

    from app.admin import admin_app
    app.register_blueprint(admin_app, url_prefix='/admin2')

    # Data-processing, upload, user and admin features are not part of the public
    # viewer.  They are only reachable when ENABLE_PLATFORM=1 (and have no
    # authentication of their own on several routes), so keep them off on a
    # public deployment.
    platform_views = {
        'upload_page', 'home', 'get_presigned_post', 'process_sra', 'run_multiqc',
        'run_interproscan', 'run_e2p2', 'run_generate_network', 'run_merge_files',
        'get_sra_id', 'get_metadata', 'longtask', 'taskstatus', 'create_blastdb',
        'create_species', 'finished_upload', 'upload', 'run_dendrogram',
        'favorites', 'upload_expression',
    }
    platform_blueprints = {'admin_app', 'userdata_app', 'admin', 'security'}

    @app.before_request
    def block_platform_features():
        if app.config.get('ENABLE_PLATFORM'):
            return None
        endpoint = request.endpoint or ''
        blueprint, _, view = endpoint.rpartition('.')
        if blueprint in platform_blueprints or request.path.startswith('/gartenlaube'):
            abort(404)
        if blueprint in ('data_app', 'data') and view in platform_views:
            abort(404)
        return None

    admin = Admin(app, name='Omicsdb', url='/gartenlaube')
    from flask_admin.contrib.sqla.filters import BooleanEqualFilter

    class MyModelView(ModelView):
        column_list = ('id', 'name', 'description')

    class UserView(ModelView):
        column_list = ('id', 'email', 'active', 'roles')

    class SampleDescriptionView(ModelView):
        column_filters = ('species', 'sampleDescription')

    admin.add_view(MyModelView(Role, db.session))
    admin.add_view(UserView(User, db.session))
    admin.add_view(SampleDescriptionView(expressioninfo, db.session))



    @app.route('/lists', methods=['GET', 'POST'])
    @app.route('/lists/', methods=['GET', 'POST'])
    @app.route('/lists/<list_id>')
    @login_required
    def lists(list_id=None):
        user = current_user
        if list_id != None:
            list_data = genelist(user.email).view(list_id)
            return render_template('accounts/view_list.html')

        if request.method == 'POST':
            log.debug("%s", request.form["event"])
            if request.form["event"] == "create":
                list_name = request.form['list_name']
                genelist(user.email).create(list_name)
                flash('List created', 'success')

            if request.form["event"] == "add":
                gene, tax_id, list_name = request.form["gene"], request.form["tax_id"], request.form["list_name"]
                genelist(user.email).add_to(str(gene), str(tax_id), str(list_name))
                flash('Gene added', 'success')
            elif request.form["event"] == "remove":
                genelist(user).delete_from(
                    request.form["gene"], request.form["tax_id"], request.form["list_name"])
                flash('Gene removed', 'success')

        lists = genelist(user.email).getlists().data()
        return render_template('accounts/user_main.html', user=user, lists=lists)
    return app
