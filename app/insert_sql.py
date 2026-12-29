# -*- coding: utf-8 -*-
"""
Created on Sun Jan 26 20:22:26 2020

@author: OESTHANS
"""
#import sqlite3
from neo4j import GraphDatabase
import mysql.connector
import glob
import os
import pandas as pd
import glob

from app import db
from app.models import expression, expressioninfo


#conn = sqlite3.connect('app.db')
driver = GraphDatabase.driver(os.environ.get('NEO4J_URI', 'bolt://localhost:7687'), auth=(os.environ.get('NEO4J_USER', 'neo4j'), os.environ.get('NEO4J_PASSWORD', 'neo4j')))


def get_db():
    neo4j_db = driver.session()
    return neo4j_db


#c = conn.cursor()
conn = mysql.connector.connect(
    host="localhost",
    database="omicsdb",
    user="root",
    password=os.environ.get('MYSQL_PASSWORD')
)
c = conn.cursor()

#tax_ids = glob.glob("/var/www/s3/species/*/SRA")

samples = []
tax_id = ["3486"]

files = glob.glob("/home/oesthans/Downloads/"+str(tax_id)+"/*/abundance.tsv")
tmp = []
for file in files:
    print(file)
    data = open(file, "r")
    next(data)
    sample = file.split("/")[-2].split(".")[0].strip()
    samples.append(sample)

    for line in data:
        line = line.strip().split("\t")
        name = str(lipane[0].split("|")[-1])

        tmp.append([str(species), name, line[4], sample])

df = pd.DataFrame(tmp, columns=["Species", "Accession", "Exp", "Sample"])


for tax_id in tax_ids:
    print(tax_id)
    #tax_id = tax_id.split("/")[5]
    os.chdir("/var/www/s3/species/"+tax_id+"/SRA/")
    extension = 'tsv'
    all_filenames = [i for i in glob.glob('*/abundance.{}'.format(extension))]
    if len(all_filenames) > 0:
        # combine all files in the list
        combined_csv = pd.concat([pd.read_csv(f, sep="\t", index_col=0, usecols=[0, 4])
                                  for f in all_filenames], axis=1)
        # export to csv
        combined_csv.to_csv(tax_id+"_merged.exp", index=True,
                            header=[p.split("\\")[0] for p in all_filenames], encoding='utf-8-sig', sep="\t")


print(samples)
db4j = get_db()
data = db4j.run("""UNWIND $batch as accession
                        MATCH (s:SRA {run_accession:accession})
                        RETURN s.run_accession as accession,s.sample_description as sample_description, s.study_accession as study, s.dev_stage as dev_stage, s.replicate as replicate, s.sample_alias as alias, s.sample_description as desc, s.tissue as tissue
                        """, batch=samples)

expinfo = expressioninfo.query.filter(
    expressioninfo.species.in_([species])).all()

for i in data:
    x = (int(species), "", i["study"], i["accession"], i["accession"],
         i["dev_stage"]+i["replicate"]+i["desc"], "", i["tissue"])
    print(i["sample_description"])
    if i["accession"] not in expinfo:
        u = expressioninfo(species=species, array="", experiment=i["study"], sample=i["accession"],
                           sampleName=i["alias"], sampleDescription=i["sample_description"], log2="", tissue=i["tissue"])

    db.session.add(u)
db.session.commit()

#c.executemany('INSERT INTO expressioninfo VALUES (?,?,?,?,?,?,?,?,?)', insert)
# Save (commit) the changes
# conn.commit()
# We can also close the connection if we are done with it.
# Just be sure any changes have been committed or they will be lost.
# conn.close()
#id,species,accession,exp,   sample

#samples = []
#count = 0
#insert = []
# for i in data[1:]:
#    i = i.strip().split("\t")
#    for j in range(1,len(i)):
#        count+=1
#        insert.append((int(tax_id), i[0],i[j],filenames[j].split("/")[0]))
#        if count %1000==0:
#            print(count)
#            c.executemany('INSERT INTO expression(species, accession, exp, sample) VALUES (%s,%s,%s,%s)', insert)
#            conn.commit()
#            insert = []


# We can also close the connection if we are done with it.
# Just be sure any changes have been committed or they will be lost.
samples = [p.split("/")[0] for p in all_filenames]

#db4j = get_db()
# data = db4j.run("""UNWIND $batch as accession
#                    MATCH (s:SRA {run_accession:accession})
#                    RETURN s.run_accession as accession,s.sample_description as sample_description, s.study_accession as study, s.dev_stage as dev_stage, s.replicate as replicate, s.sample_alias as alias, s.sample_description as desc, s.tissue as tissue""", batch=samples)
#insert = []
# for i in data:
#    insert.append([int(tax_id), "-"])#, i["study"], i["accession"]])#, i["accession"], i["dev_stage"]+i["replicate"]+i["desc"], "0", i["tissue"]])
#    #print((int(tax_id), "-", i["study"], i["accession"], i["accession"], i["dev_stage"]+" "+i["replicate"]+" "+i["desc"], 0, i["tissue"]))
#    c.execute("INSERT INTO expressioninfo (species, array, experiment, sample, sampleName, sampleDescription, log2, tissue) VALUES (%s, '%s', '%s', '%s', '%s', '%s', %s, '%s')" % (int(tax_id), "-", i["study"], i["accession"], i["accession"], i["desc"], 0, i["tissue"]))
# print(insert)


print(len(insert))


conn.commit()
insert = []


p = 0
for i in expinfo:
    print(i)
    for row in df[df["Sample"] == i.sample].iterrows():
        p += 1
        if row[1]["Accession"] not in expinfo:
            u = expression(species=int(row[1]["Species"]), accession=row[1]["Accession"], exp=float(
                row[1]["Exp"]), sample=i.sample)
            db.session.add(u)

        if p % 100000 == 0:
            print(p)
            db.session.commit()
db.session.commit()


#samples = []
#count = 0
#insert = []
# for i in data[1:]:
##    i = i.strip().split("\t")
#    for j in range(1,len(i)):
#        count+=1
#        samples.append(filenames[j])
#        insert.append((int(tax_id), i[0],i[j],filenames[j].split("/")[0]))
#        if count %1000==0:
#            c.executemany('INSERT INTO expression(species, accession, exp, sample) VALUES (%s,%s,%s,%s)', insert)
#            conn.commit()
#            insert = []
# We can also close the connection if we are done with it.
# Just be sure any changes have been committed or they will be lost.


#VALUES( value1,    value2 ,...);

#data = open("cannabis_insert.txt","r")
# next(data)
#insert = []
#count = 0
conn.close()
