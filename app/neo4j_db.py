"""Single shared Neo4j driver (connection-pooled, thread-safe)."""
import os
from flask import g, has_app_context
from neo4j import GraphDatabase

driver = GraphDatabase.driver(
    os.environ.get('NEO4J_URI', 'bolt://localhost:7687'),
    auth=(os.environ.get('NEO4J_USER', 'neo4j'),
          os.environ.get('NEO4J_PASSWORD', 'neo4j')))


def get_db():
    """Return a new session.

    Inside an app context every session is also closed on teardown, so a
    forgotten or skipped ``close()`` can no longer leak a pooled connection.
    """
    session = driver.session()
    if has_app_context():
        g.setdefault('_neo4j_sessions', []).append(session)
    return session


def close_sessions(exc=None):
    for session in g.pop('_neo4j_sessions', []):
        try:
            session.close()
        except Exception:
            pass
