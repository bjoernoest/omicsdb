import os
# -*- coding: utf-8 -*-
from neo4j import GraphDatabase
import pandas as pd

from app import db
from app.models import expression, expressioninfo
import glob

from app import create_app
app = create_app('plants')

app.app_context().push()

driver = GraphDatabase.driver(os.environ.get('NEO4J_URI', 'bolt://localhost:7687'), auth=(os.environ.get('NEO4J_USER', 'neo4j'), os.environ.get('NEO4J_PASSWORD', 'neo4j')))


def get_db():
    neo4j_db = driver.session()
    return neo4j_db

# Alternatively, use the with-statement to take care of setup and teardown:

# def my_function():

#data = open("/home/hansen/expression.csv","r").readlines()


species = 4558
samples = []
files = glob.glob("/var/www/s3/species/"+str(species)+"/SRA/*/abundance.tsv")
tmp = []
for file in files:
    print(file)

    data = open(file, "r").readlines()
    #next(data)
    sample = file.split("/")[-2].split(".")[0].strip()
    samples.append(sample)

    for line in data[1:]:
        line = line.strip().split("\t")
        name = str(line[0].split("|")[-1])

        tmp.append([str(species), name, line[4], sample])

df = pd.DataFrame(tmp, columns=["Species", "Accession", "Exp", "Sample"])


expinfo = expressioninfo.query.filter(
    expressioninfo.species.in_([species])).all()


print(df.head())
df.to_csv("/var/www/df.txt",sep ="\t")

# for i in expinfo:
#    db.session.delete(i)
# db.session.commit()


#exp = expression.query.filter(expression.species.in_([species])).all()
# for i in exp:
#    db.session.delete(i)
# db.session.commit()


db4j = get_db()
data = db4j.run("""UNWIND $batch as accession
            MATCH (s:SRA {run_accession:accession})
            RETURN s.run_accession as accession,s.sample_description as sample_description, s.study_accession as study, s.dev_stage as dev_stage, s.replicate as replicate, s.sample_alias as alias, s.sample_description as desc, s.tissue as tissue
            """, batch=samples)


for i in data:
    x = (str(species), "", i["study"], i["accession"], i["accession"],
         i["dev_stage"]+i["replicate"]+i["desc"], "", i["tissue"])
    if i["accession"] not in expinfo:
        u = expressioninfo(species=species, array="", experiment=i["study"], sample=i["accession"],
                sampleName=i["alias"], sampleDescription=i["sample_description"], log2="1", tissue=i["tissue"][0:49])

    db.session.add(u)
db.session.commit()

#express = expression.query.filter(expression.species.in_([int(species)]))
# for i in express:

#    db.session.delete(i)
# expinfo = expressioninfo.query.filter(
#    expressioninfo.species.in_([species])).all()

print("upload exp")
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

#expinfo  = expressioninfo.query.filter(expressioninfo.species.in_([species])).all()

#p = 0
# for i in expinfo:
#    for row in df[df["Sample"]==i.sample].iterrows():
#        p+=1
#
#        u = expression(species=int(row[1]["Species"]),accession=row[1]["Accession"],exp=float(row[1]["Exp"]),sample=i.sample)
#        db.session.add(u)
#
#        if p % 10000 == 0:
#            print(p)
#            db.session.commit()
# db.session.commit()
# print(p)
# for i in range(1,len(data)):
#    if "," in data[i]:
#        p = data[i].strip().split(",")
#    else:
#        p = data[i].strip().split("\t")
#
#    try:
#        u = expression(species=int(p[1]),accession=p[2],exp=float(p[3]),sample=p[4])
#        db.session.add(u)
#    except:
#        print(p)
#    if i % 10000 == 0:
#        print(i)
#        db.session.commit()


#v = open('test.txt','w')
# v.write('\n'.join(tmp))
# v.close()
