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


#c = conn.cursor()
conn = mysql.connector.connect(
    host="localhost",
    database="omicsdb",
    user="root",
    password=os.environ.get('MYSQL_PASSWORD')
)

c = conn.cursor()

tax_ids = ["3702"]

tax_ids = glob.glob("/var/www/s3/species/*/SRA")
tax_ids = [p.split("/")[-2] for p in tax_ids]
samples = []
extension = 'tsv'

for tax_id in tax_ids:
    os.chdir("/var/www/s3/species/"+tax_id+"/SRA/")
    files = glob.glob("*/abundance.{}".format(extension))
    print(files)
    tmp = []
    for file in files:
        print(file)
        data = open(file, "r")
        next(data)
        sample = file.split("/")[-2].split(".")[0].strip()
        samples.append(sample)

        for line in data:
            line = line.strip().split("\t")
            name = str(line[0].split("|")[-1])
            tmp.append([tax_id, name, line[4], sample])

    df = pd.DataFrame(tmp, columns=["Species", "Accession", "Exp", "Sample"])

    if len(files) > 0:
        # combine all files in the list
        combined_csv = pd.concat(
            [pd.read_csv(f, sep="\t", index_col=0, usecols=[0, 4]) for f in files], axis=1)
        # export to csv
        combined_csv.to_csv(tax_id+"_merged.exp", index=True,
                            header=[p.split("\\")[0] for p in files], encoding='utf-8-sig', sep="\t")

    print(samples)
    db4j = get_db()
    data = db4j.run("""UNWIND $batch as accession
            MATCH (s:SRA {run_accession:accession})
            RETURN s.run_accession as accession,s.sample_description as sample_description, s.study_accession as study, s.dev_stage as dev_stage, s.replicate as replicate, s.sample_alias as alias, s.sample_description as desc, s.tissue as tissue
            """, batch=samples)

    expinfo = expressioninfo.query.filter(
        expressioninfo.species.in_([int(tax_id)])).all()
    expinfo = [p.sample for p in expinfo]
    new_samples = []
    for i in data:
        tissue = i["tissue"]
        if len(tissue) > 20:
            tissue = tissue[0:20]
        x = (int(tax_id), "", i["study"], i["accession"], i["accession"],
             i["dev_stage"]+i["replicate"]+i["desc"], "", tissue)

        print("desc: "+i["sample_description"])
        if i["accession"] not in expinfo:
            u = expressioninfo(species=tax_id, array="RNA-SEQ", experiment=i["study"], sample=i["accession"],
                               sampleName=i["alias"], sampleDescription=i["sample_description"], log2=0, tissue=tissue)
            db.session.add(u)
            new_samples.append(i["accession"])
        else:
            print("skipping "+i["accession"])
    db.session.commit()

    p = 0
    for i in new_samples:
        for row in df[df["Sample"] == i].iterrows():
            p += 1

            # if row[1]["Accession"] not in expinfo:
            u = expression(species=int(row[1]["Species"]), accession=row[1]["Accession"], exp=float(
                row[1]["Exp"]), sample=i)
            db.session.add(u)
            if p % 10000 == 0:
                print(p)
                db.session.commit()
    db.session.commit()

conn.close()
db4j.close()
print("Done")
print(df.shape)
