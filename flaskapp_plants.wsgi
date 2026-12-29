#!/usr/bin/python
from app import create_app
import sys
import logging
logging.basicConfig(stream=sys.stderr)
sys.path.insert(0, "/var/www/omicsdb/")

#from app import app as application

application = create_app('plants')
#import subdomaindevserver
