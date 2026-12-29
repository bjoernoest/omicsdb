import os
# -*- coding: utf-8 -*-
"""
Created on Mon Feb 19 18:32:58 2018

@author: oesthansen
"""
import pandas as pd
from collections import defaultdict
from neo4j import GraphDatabase
driver = GraphDatabase.driver(os.environ.get('NEO4J_URI', 'bolt://localhost:7687'), auth=(os.environ.get('NEO4J_USER', 'neo4j'), os.environ.get('NEO4J_PASSWORD', 'neo4j')))


def get_db():
    # if not hasattr(g, 'neo4j_db'):
    neo4j_db = driver.session()
    return neo4j_db


db = get_db()


df = pd.read_csv("/home/oesthans/Downloads/BIOGRID-ALL-4.2.191.tab3.txt", sep="\t")

df = df[['Systematic Name Interactor A',
         'Systematic Name Interactor B', 'Experimental System',
         'Experimental System Type', 'Organism ID Interactor A', 'Organism ID Interactor B']]


tmp = df[df['Organism ID Interactor A'] == 511145]

tmp['Organism ID Interactor A'] = 83333
tmp['Organism ID Interactor B'] = 83333

input_list = [list(p) for p in tmp.values]
data = db.run("""
    UNWIND $input_list as row
    MATCH (a:gene {locusName: row[0], species: toString(row[4]) })              
    MATCH (b:gene {locusName: row[1], species: toString(row[5]) }) 
    MERGE (a)-[:relationship {rel_type:row[3], method:row[2]}]-(b)             
    """, input_list=input_list)

tmp = []
