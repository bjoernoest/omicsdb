import os

from neo4j import GraphDatabase
driver = GraphDatabase.driver(os.environ.get('NEO4J_URI', 'bolt://localhost:7687'), auth=(os.environ.get('NEO4J_USER', 'neo4j'), os.environ.get('NEO4J_PASSWORD', 'neo4j')))


query = """ UNWIND $batch as row
            MATCH (g:gene {name: row[0] } )
            MERGE (o:Ortholog {name: row[1] } )
            MERGE (g)-[:belongs_to]-(o)
            """

count = 0
data = open("/home/oesthans/Downloads/coffea_pep.faa.emapper.annotations", "r")
tmp = []
for i in data:
    i = i.strip().split("\t")
    for j in i[9].split(","):
        tmp.append([i[0], j])
        count += 1
        if count % 1000 == 0:
            neo4j_db = driver.session()
            neo4j_db.run(query, batch=tmp)
            neo4j_db.close()
            print(count)
            tmp = []


neo4j_db = driver.session()

neo4j_db.run(query, batch=tmp)

neo4j_db.close()
