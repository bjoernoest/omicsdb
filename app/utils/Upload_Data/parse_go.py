import os
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Fri Jan  3 20:27:07 2020

@author: oesthans
"""
from neo4j import GraphDatabase
driver = GraphDatabase.driver(os.environ.get('NEO4J_URI', 'bolt://localhost:7687'), auth=(os.environ.get('NEO4J_USER', 'neo4j'), os.environ.get('NEO4J_PASSWORD', 'neo4j')))


def get_db():
    # if not hasattr(g, 'neo4j_db'):
    neo4j_db = driver.session()
    return neo4j_db


db = get_db()
data = db.run("""
MATCH (g:gene)--(r:Reaction) WHERE g.species in [559292,284812] 
return g.species as tax_id,g.name as name, id(g) as id, r.Reaction_id as reaction""")

id_list = []

for i in data:
    id_dic[i["id"]] = i["name"]

tmp = []
edgelists = []
for edgelist in edgelists:
    data = open(edgelist, "r")
    for edge in data:
        edge = edge.strip().split()
        if edge[0] in id_dic and edge[1] in id_dic:
            tmp.append([id_dic[edge[0]]+"\t"+id_dic[edge[1]]+"\t"+edge[2]])

v = open("cosine_edges.edgelist", "w")
v.write("\n".join(tmp))
v.close()
