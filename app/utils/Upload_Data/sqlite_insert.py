# -*- coding: utf-8 -*-
from neo4j import GraphDatabase
import mysql.connector
import glob
import os
import pandas as pd
import glob

from app import db
from app.models import expression, expressioninfo

from app import create_app
app = create_app('settings_test')

app.app_context().push()

driver = GraphDatabase.driver(os.environ.get('NEO4J_URI', 'bolt://localhost:7687'), auth=(os.environ.get('NEO4J_USER', 'neo4j'), os.environ.get('NEO4J_PASSWORD', 'neo4j')))


def get_db():
    neo4j_db = driver.session()
    return neo4j_db


# c = conn.cursor()
conn = mysql.connector.connect(
    host="localhost",
    database="omicsdb",
    user="root",
    password=os.environ.get('MYSQL_PASSWORD')
)

c = conn.cursor()

tax_ids = ["67593"]  # tax_ids = glob.glob("/var/www/s3/species/*/SRA")
samples = []
extension = 'tsv'

for tax_id in tax_ids
 files = glob.glob("app/static/species/"+str(tax_id)+"/SRA/*/abundance.{}".format(extension))
  # os.chdir("/var/www/s3/species/"+tax_id+"/SRA/")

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

    if len(files) > 0:
        # combine all files in the list
        combined_csv = pd.concat([pd.read_csv(f, sep="\t", index_col = 0, usecols = [0, 4]) for f in files], axis = 1)
        # export to csv
        combined_csv.to_csv(tax_id+"_merged.exp", index=True, header=[p.split("\\")[0] for p in files], encoding='utf-8-sig', sep= "\t")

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
            u = expressioninfo(species=species, array= "", experiment = i["study"], sample = i["accession"], sampleName = i["alias"], sampleDescription = i["sample_description"], log2 = "", tissue = i["tissue"])
        else:
            print("skipping "+i["accession"])
        db.session.add(u)
    db.session.commit()

    p = 0
    for i in expinfo:
        print(i)
        for row in df[df["Sample"] == i.sample].iterrows():
            p += 1
            if row[1]["Accession"] not in expinfo:
                u = expression(species=int(row[1]["Species"]), accession=row[1]["Accession"], exp=float(
                    row[1]["Exp"]), sample=i.sample)
                db.session.add(u)
            if p % 10000 == 0:
                print(p)
                db.session.commit()
    db.session.commit()

conn.close()
db4j.close()
print("Done")
