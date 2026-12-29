import os
import glob

from neo4j import GraphDatabase
from datetime import datetime


driver = GraphDatabase.driver(os.environ.get('NEO4J_URI', 'bolt://localhost:7687'), auth=(os.environ.get('NEO4J_USER', 'neo4j'), os.environ.get('NEO4J_PASSWORD', 'neo4j')))


def get_db():
    neo4j_db = driver.session()
    return neo4j_db


def add_file(tax_id, user, date, prefix, path, filename):
    db = get_db()
    query = """
        MATCH (s:Species {tax_id: $tax_id })
        MERGE (f:File {user: $user,type:$prefix, filename: $filename })
        SET f.date = $date
        SET f.path = $path
        MERGE (s)-[:HAS_FILE {type:{prefix}}]-(f)
        """
    data = db.run(query, tax_id=str(tax_id), user=user, path=path,
                  date=date, filename=filename, prefix=prefix)
    db.close()


files = glob.glob("/var/www/s3/blast/*.fa")

for file in files:
    tax_id = file.split("/")[-1].split(".")[0]
    path = "/var/www/s3/blast/"
    add_file(tax_id, "auto", path=path, date=datetime.now(), filename=file, prefix="blastDB")
    print(tax_id)
