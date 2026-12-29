import os
import tempfile
from dotenv import load_dotenv

basedir = os.path.abspath(os.path.dirname(__file__))
load_dotenv(os.path.join(basedir, '.env'))

_BROKER = os.environ.get('CELERY_BROKER_URL', 'redis://localhost:6379/0')


class BaseConfig(object):
    """Production defaults. Secrets come from the environment / .env file."""
    domainpath = "base"
    DATABASE_KINGDOM = ["Reference", "Mammals", "Plants", "Fungi"]

    DEBUG = False
    TESTING = False
    DEBUG_TB_ENABLED = False
    DEBUG_TB_INTERCEPT_REDIRECTS = False

    # Required: create_app() refuses to start without it outside dev/testing.
    SECRET_KEY = os.environ.get('SECRET_KEY')
    PERMANENT_SESSION_LIFETIME = 60 * 60 * 24 * 30

    # Flask-Security
    SECURITY_REGISTERABLE = False
    SECURITY_PASSWORD_HASH = 'bcrypt'
    SECURITY_PASSWORD_SALT = os.environ.get('SECURITY_PASSWORD_SALT')

    # Mail
    MAIL_DEFAULT_SENDER = 'noreply@omicsdriven.com'
    MAIL_SERVER = 'smtp.googlemail.com'
    MAIL_PORT = 587
    MAIL_USE_TLS = True
    MAIL_USERNAME = os.environ.get('MAIL_USERNAME')
    MAIL_PASSWORD = os.environ.get('MAIL_PASSWORD')

    # Object storage
    S3_KEY = os.environ.get('S3_KEY')
    S3_SECRET = os.environ.get('S3_SECRET')
    S3_BUCKET = "omicsdb-1"
    BASEDIR = os.environ.get('BASEDIR', '/var/www/s3/blast/')
    UPLOADED_PHOTOS_DEST = '/var/uploads'

    # Login, admin, uploads and data-processing routes (off for the public viewer)
    ENABLE_PLATFORM = os.environ.get('ENABLE_PLATFORM', '0') == '1'

    # Databases / queues
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        'DATABASE_URL', 'sqlite:///' + os.path.join(basedir, 'app.db'))
    SQLALCHEMY_RECORD_QUERIES = False
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    NEO4J_URI = os.environ.get('NEO4J_URI', 'bolt://localhost:7687')
    NEO4J_USER = os.environ.get('NEO4J_USER', 'neo4j')
    NEO4J_PASSWORD = os.environ.get('NEO4J_PASSWORD', 'neo4j')
    CELERY_BROKER_URL = _BROKER
    CELERY_RESULT_BACKEND = _BROKER
    CACHE_TYPE = "SimpleCache"

    # Indexed FASTA/GFF files (e.g. a mounted S3 drive); one subfolder per tax_id
    SPECIES_ROOT = os.environ.get('SPECIES_ROOT', '/var/www/s3/species')

    # BLAST
    BLAST_ENABLED = True
    BLAST_TMP_DIR = tempfile.mkdtemp()
    BLASTP_PATH = 'blastp'
    BLASTP_DB_PATH = os.environ.get('BLASTP_DB_PATH', 'D:/blast/db/ath_db')
    BLASTN_PATH = 'blastn'
    BLASTN_DB_PATH = os.environ.get('BLASTN_DB_PATH', 'D:/blast/db/ath_cds_db')
    BLASTP_CMD = BLASTP_PATH + ' -db <DB> -query <IN> -out <OUT> -outfmt 6 -num_threads 1'
    BLASTN_CMD = (BLASTN_PATH + ' -db ' + BLASTN_DB_PATH +
                  ' -query <IN> -out <OUT> -outfmt 6 -num_threads 1')


class DevelopmentConfig(BaseConfig):
    DEBUG = True
    TESTING = True
    DEBUG_TB_ENABLED = True
    SQLALCHEMY_RECORD_QUERIES = True
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'dev-only-insecure-key'
    SECURITY_PASSWORD_SALT = os.environ.get('SECURITY_PASSWORD_SALT') or 'dev-only-salt'


class TestingConfig(DevelopmentConfig):
    pass


class mammalsConfig(BaseConfig):
    DATABASE_KINGDOM = ["Mammals", "Reference"]
    domainpath = "mammals"


class plantsConfig(BaseConfig):
    DATABASE_KINGDOM = ["Plants", "Reference"]
    domainpath = "plants"


class pathogensConfig(BaseConfig):
    DATABASE_KINGDOM = ["Fungi", "Reference"]
    domainpath = "pathogens"
