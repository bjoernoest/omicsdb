import os
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Sat Jan  4 15:08:17 2020

@author: oesthans
"""

from neo4j import GraphDatabase
driver = GraphDatabase.driver(os.environ.get('NEO4J_URI', 'bolt://localhost:7687'), auth=(os.environ.get('NEO4J_USER', 'neo4j'), os.environ.get('NEO4J_PASSWORD', 'neo4j')))


def get_db():
    # if not hasattr(g, 'neo4j_db'):
    neo4j_db = driver.session()
    return neo4j_db


tmp = []
fasta = open("orf_trans.fasta")
for i in fasta:
    if ">" in i:
        i = i.strip().split()

        tmp.append(i[0]+"\t"+i[1]+"\t"+i[2].split(":")[1])

v = open("yeast.tsv", "w")
v.write("\n".join(tmp))
v.close()


tmp = []
fasta = open("peptide.fa")
for i in fasta:
    if ">" in i:
        i = i.strip().split()
        tmp.append(i[0].split(":")[0]+"\t"+i[1].split("|")[0]+"\t"+i[1].split("|")[1])

v = open("pombe.tsv", "w")
v.write("\n".join(tmp))
v.close()

    MERGE (g: gene {species:})


tmp = []
evidence_codes = ["EXP", "IDA", "IPI", "IMP", "IGI", "IEP"]
files = ["pombase.gaf"]  # ",
for f in files:
    data = open(f)
    for i in data:
        if i[0] != "!":
            i = i.strip().split("\t")
            if i[6] in evidence_codes:
                tmp.append("\t".join([i[1], i[4], i[6]]))


db = get_db()
data = db.run("""
UNWIND $batch as row
MATCH (g:gene {name:row[0])})
MATCH (o:Ontology {name:row[1]})
MERGE (g)-[:annotated_with {evidence_code:row[2], source:"GeneOntology.org"}]-(o)""", batch=tmp)

id_list = []

v = open("go_pombe.tsv", "w")
v.write("\n".join(tmp))
v.close()


data = open("BIOGRID-ALL-3.5.180.tab2.txt").readlines()
# 284812
tmp = []
for i in data:
    i = i.strip().split("\t")
    # if i[15]=="559292" and i[16]=="559292":
    if i[15] == "284812" and i[16] == "284812":
        # print(i)
        # 284812

        tmp.append("\t".join([i[5], i[6], i[11], i[12], i[17]]))


v = open("pombe_interactions.tsv", "w")
v.write("\n".join(tmp))
v.close()
