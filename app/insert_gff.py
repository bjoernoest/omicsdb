import os
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Thu Jul  2 14:54:54 2020

@author: oesthans
"""
from neo4j import GraphDatabase

driver = GraphDatabase.driver(os.environ.get('NEO4J_URI', 'bolt://localhost:7687'), auth=(os.environ.get('NEO4J_USER', 'neo4j'), os.environ.get('NEO4J_PASSWORD', 'neo4j')))


def get_db():
    neo4j_db = driver.session()
    return neo4j_db


db = get_db()
count = 0
tax_id = "70448"

data = open("/home/oesthans/Downloads/70448_gff_Ostta4221_3_GeneCatalog_20161028.gff3")

for i in data:
    i = i.strip().split("\t")
    if len(i) > 8:
        if i[2] == "gene":
            # print(i)
            count += 1
            # print(count)
            # print(i)
            chr, start, stop, strand = i[0], i[3], i[4], i[6]
            transcriptName = i[8].split(";")[4].split("=")[1].split(":")[-1]

            locusName = i[8].split(";")[1].split("=")[1].split(":")[-1].split("|")[-1]
            peptideName = i[8].split(";")[3].split("=")[1].split(":")[-1]

            print(locusName, peptideName, transcriptName)
            #synonym = i[8].split(";")[1].split("=")[1]

            data = db.run("""MERGE (s:gene {transcriptName:$transcriptName, species:$tax_id})
                        set s.function= "Unknown Function"
                        set s.peptideName = $peptideName
                        set s.name = $transcriptName
                        set s.locusName = $locusName
                        set s.start = $start
                        set s.start = $start
                        set s.strand = $strand
                        set s.chr = $chr""", strand=strand,  transcriptName=transcriptName, peptideName=peptideName, locusName=locusName, start=start, stop=stop, chr=chr, tax_id=tax_id)


db.close()
print(peptideName)
