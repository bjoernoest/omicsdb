import os
import gzip
import glob
from neo4j import GraphDatabase
driver = GraphDatabase.driver(os.environ.get('NEO4J_URI', 'bolt://localhost:7687'), auth=(os.environ.get('NEO4J_USER', 'neo4j'), os.environ.get('NEO4J_PASSWORD', 'neo4j')))

files = glob.glob("app/static/species/*/*.gz")
print(files)
for in_file in files:
    tmp = []
    if 'gff' in in_file:
        tax_id = int(in_file.split("/")[3])
        print(tax_id, in_file)
        with gzip.open(in_file, 'rb') as f:
            file_content = f.readlines()
        for i in file_content:
            try:
                i = i.decode("utf-8")
                if '#' not in i:
                    i = i.strip().split("\t")
                    if i[2] == 'mRNA':
                        tmp.append([i[8].split(";")[1].split(
                            "Name=")[1], i[3], i[4], i[0]])
            except:
                print(i)
        print("total "+str(len(tmp)))
        neo4j_db = driver.session()

        query = """ UNWIND $batch as row
            MATCH (g:gene {species: $tax_id}) where g.transcriptName = row[0]
            SET g.start = row[1]
            SET g.stop = row[2]
            SET g.chr = row[3]
            """
        neo4j_db.run(query, tax_id=tax_id, batch=tmp)
        neo4j_db.close()
