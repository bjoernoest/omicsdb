#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Sun Sep 29 08:50:02 2019

@author: oesthans
"""
from flask import current_app, flash
from flask_security import UserMixin, RoleMixin
from sqlalchemy.orm import relationship, backref
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import create_engine, Boolean, DateTime, Column, Integer, \
    String, ForeignKey
from app import db
from app.utils import generate_network
from app.utils.generate_network import generateNetwork
from collections import defaultdict, Counter
import os
import re
import uuid
import pandas as pd
import glob
from sqlalchemy import text, bindparam
from app.neo4j_db import driver, get_db

from sqlalchemy import create_engine

import logging
log = logging.getLogger(__name__)


engine = create_engine(os.environ.get('DATABASE_URL', 'sqlite:///app.db'))


basedir = 'app/static/species/'


def lucene_escape(text):
    """Escape Lucene query syntax so user input can't break the fulltext query."""
    return re.sub(r'([\\+\-!(){}\[\]^"~*?:/&|])', r'\\\1', str(text))


# Network styling lives in app/utils/generate_network.py.
# The helpers below build the subgraphs that feed it.

def _gene_name_variants(names):
    """Identifiers as typed plus upper case (ids are stored upper case, users type either)."""
    out = []
    for n in names:
        n = str(n).strip()
        if n:
            out += [n, n.upper()]
    return list(dict.fromkeys(out))


def _top_neighbours(db, k, names=None, tax_id=None, ids=None):
    """For each seed gene: the element ids of its k strongest :relationship neighbours.

    Seeds are given either by identifier (name, transcript or locus name, using
    the indexes on those properties) or by element id.
    """
    if ids is not None:
        seed = "UNWIND $ids AS sid MATCH (n:gene) WHERE elementId(n) = sid"
    else:
        seed = ("MATCH (n:gene) WHERE (n.transcriptName IN $names OR n.locusName IN $names "
                "OR n.name IN $names) AND ($tax_id IS NULL OR n.species = $tax_id)")
    query = seed + """
        CALL {
            WITH n
            MATCH (n)-[r:relationship]-(b:gene)
            WITH b, max(toFloat(r.value)) AS w
            ORDER BY w DESC LIMIT $k
            RETURN collect(elementId(b)) AS nb
        }
        RETURN elementId(n) AS seed, nb"""
    return db.run(query, names=names, tax_id=tax_id, ids=ids, k=int(k)).data()


def _induced_subgraph(db, ids):
    """Node properties, live degree and every :relationship edge among the given genes."""
    query = """
        UNWIND $ids AS id
        MATCH (a:gene) WHERE elementId(a) = id
        OPTIONAL MATCH (a)-[r:relationship]-(c:gene)
        WHERE elementId(c) IN $ids AND elementId(a) < elementId(c)
        WITH a, collect(CASE WHEN r IS NULL THEN null ELSE
            {source: startNode(r).name, target: endNode(r).name,
             rel_type: r.rel_type, method: r.method, value: r.value} END) AS edges
        RETURN a{.name, .function, .species, .species_name, .transcriptName,
                 .locusName, .orthologs, .tf, ec: a.EC,
                 degree: COUNT { (a)-[:relationship]-() }} AS node, edges"""
    rows = db.run(query, ids=list(ids)).data()
    nodes = [r["node"] for r in rows]
    edges = [e for r in rows for e in r["edges"]]
    return nodes, edges


def gene_subgraph(names, tax_id=None, k=30, hops=1, k2=3, max_nodes=200):
    """Top-k neighbourhood of one or more genes as Cytoscape elements.

    Every query gene keeps its k strongest neighbours (by edge value); with
    hops=2 each of those adds its k2 strongest neighbours. All edges among the
    selected genes are returned, not only the ones to the query genes.
    """
    k = max(1, min(int(k), 200))
    db = get_db()
    try:
        first = _top_neighbours(db, k, names=_gene_name_variants(names),
                                tax_id=str(tax_id) if tax_id else None)
        seeds = [r["seed"] for r in first]
        selected = list(dict.fromkeys(seeds + [b for r in first for b in r["nb"]]))
        if int(hops) >= 2 and len(selected) > len(seeds):
            second = _top_neighbours(db, k2, ids=[i for i in selected if i not in seeds])
            selected = list(dict.fromkeys(selected + [b for r in second for b in r["nb"]]))
        selected = selected[:max_nodes]
        nodes, edges = _induced_subgraph(db, selected) if selected else ([], [])
    finally:
        db.close()
    return generate_network.gene_network(nodes, edges, query=names)

roles_users = db.Table('roles_users',
                       db.Column('user_id', db.Integer(),
                                 db.ForeignKey('user.id')),
                       db.Column('role_id', db.Integer(), db.ForeignKey('role.id')))


class Role(db.Model, RoleMixin):
    id = db.Column(db.Integer(), primary_key=True)
    name = db.Column(db.String(80), unique=True)
    description = db.Column(db.String(255))

    def __repr__(self):
        return '{}'.format(self.name)


class User(db.Model, UserMixin):
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(255), unique=True)
    password = db.Column(db.String(255))
    active = db.Column(db.Boolean())
    confirmed_at = db.Column(db.DateTime())
    fs_uniquifier = db.Column(db.String(64), unique=True, nullable=False,
                              default=lambda: uuid.uuid4().hex)
    roles = db.relationship('Role', secondary=roles_users,
                            backref=db.backref('users', lazy='dynamic'))

    def __repr__(self):
        return '<User {}>'.format(self.email)


class expressioninfo(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    species = db.Column(db.Integer, index=True)
    array = db.Column(db.String(12), index=True)
    experiment = db.Column(db.String(12), index=True)
    sample = db.Column(db.String(36), index=True)
    sampleName = db.Column(db.String(100))
    sampleDescription = db.Column(db.String(10000))
    log2 = db.Column(db.Integer)
    tissue = db.Column(db.String(200), index=True)
    ecotype = db.Column(db.String(200), index=True)
    location = db.Column(db.String(200), index=True)
    growth_condition = db.Column(db.String(200), index=True)
    other = db.Column(db.String(400))
    processed = db.Column(db.LargeBinary)

    # expressionData = db.relationship(

    #    'expression', backref='values', lazy='dynamic')

    def __repr__(self):
        return '<sample%r>' % (self.id)


class expression(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    species = db.Column(db.Integer, index=True)
    accession = db.Column(db.String(12), index=True)
    exp = db.Column(db.Float(12))
    sample = db.Column(db.String(12), index=True)  # , db.ForeignKey('expressioninfo.sampleName'))

    def __repr__(self):
        return '<sample%r>' % (self.id)


class Expression:
    @staticmethod
    def experiments(tax_id):
        query = text("SELECT species, sample, sampleName, sampleDescription, tissue "
                     "FROM expressioninfo WHERE species = :tax_id")
        return pd.read_sql(query, con=engine, params={"tax_id": int(tax_id)})

    @staticmethod
    def expression_values(samples, tax_id):
        query = text("SELECT sample, exp, accession FROM expression "
                     "WHERE sample IN :samples AND species = :tax_id"
                     ).bindparams(bindparam("samples", expanding=True))
        return pd.read_sql(query, con=engine,
                           params={"samples": list(samples), "tax_id": int(tax_id)})

    GROUP_COLUMNS = ("sample", "sampleName", "sampleDescription", "tissue")

    @staticmethod
    def grouped_values(tax_id, group, values):
        """Mean expression per (group, accession), aggregated in SQL.

        `group` must be one of GROUP_COLUMNS (it is placed in the query text).
        """
        if group not in Expression.GROUP_COLUMNS:
            raise ValueError("unknown group column: %s" % group)
        query = text(
            f"SELECT i.{group} AS {group}, e.accession AS accession, AVG(e.exp) AS exp "
            "FROM expressioninfo i JOIN expression e "
            "ON e.sample = i.sample AND e.species = i.species "
            f"WHERE i.species = :tax_id AND i.{group} IN :values "
            f"GROUP BY i.{group}, e.accession"
        ).bindparams(bindparam("values", expanding=True))
        return pd.read_sql(query, con=engine,
                           params={"tax_id": int(tax_id), "values": list(values)})

    @staticmethod
    def _accession_rows(tax_id, accessions):
        query = text("SELECT sample, accession, exp FROM expression "
                     "WHERE species = :tax_id AND accession IN :accessions"
                     ).bindparams(bindparam("accessions", expanding=True))
        return pd.read_sql(query, con=engine,
                           params={"accessions": list(accessions), "tax_id": int(tax_id)})

    @staticmethod
    def accession(tax_id, accessions):
        """Expression rows for the given transcript or gene ids.

        Some species (e.g. Arabidopsis) have expression per gene, while the app
        asks by transcript ("AT2G37510.1"). Ids with no rows are retried
        without their ".N" isoform suffix and returned under the requested id.
        """
        accessions = list(accessions)
        df = Expression._accession_rows(tax_id, accessions)
        found = set(df["accession"])
        fallback = {}
        for acc in accessions:
            if acc not in found:
                gene = re.sub(r"\.\d+$", "", acc)
                if gene != acc:
                    fallback.setdefault(gene, []).append(acc)
        if fallback:
            extra = Expression._accession_rows(tax_id, list(fallback))
            if len(extra):
                parts = []
                for gene, requested in fallback.items():
                    rows = extra[extra["accession"] == gene]
                    for acc in requested:
                        parts.append(rows.assign(accession=acc))
                df = pd.concat([df] + parts, ignore_index=True)
        return df


# with app.app_context():
#	u = expressioninfo(species='john', array='john@example.com', experiment="Some", sample="sample", sampleName="Nameof", sampleDescription="sampledescription", log2=1, tissue ="Roev
# >>> db.session.commit()


class dashboard:
    def noFiles():
        db = get_db()
        data = db.run("""
            MATCH (s:Species) WHERE NOT (s)-[]-(f:File)
            return s
        """).data()
        db.close()
        return data

    def update():
        db = get_db()
        data = db.run("""
            MATCH (g:gene)--(o:Ontology) with g.tax_idf as tax_id, o.namespace as ona, count(o) as oc
            MATCH (s:Species) where s.tax_id = tax_id
            MERGE (s)-[:stat_info]-(:species_stats {name:ona, value:oc})
            """)
        db.close()
        return data


class Species:
    def __init__(self):
        self.phyClass = current_app.config["DATABASE_KINGDOM"]

    def createSpecies(self, tax_id):
        db = get_db()
        query = '''
               MATCH (k:kingdom) WHERE k.name = $kingdom
               MATCH (t:Taxonomy {tax_id: $tax_id })
                MATCH (x:Stats {type:"biological_process"})
                MERGE (n:Species {tax_id: $tax_id })
                SET n.kingdom = "Plants"
                set n.genome_version  = "Not defined"
                SET n.name = t.name
                MERGE (n)-[:IS_A]-(k)
                MERGE (n)-[:stat_info {value:0}]-(x)
               '''
        db.run(query, kingdom=self.phyClass, tax_id=tax_id)
        try:
            os.makedirs('app/static/species/'+str(tax_id))
            os.makedirs('app/static/species/'+str(tax_id)+'/SRA')

            return 'Success'
        # check if folder exists, otherwise create.
        except OSError as e:
            return e

    def get_faidx(self, tax_id, file_type):
        db = get_db()
        query = """
        MATCH (n:Species {tax_id:$tax_id })-[:HAS_FILE]-(f:File {type: $file_type } )-[]-(p:File {type:'faidx'} )
        RETURN p ORDER BY p.path
        """
        data = db.run(query, tax_id=tax_id, file_type=file_type).data()
        db.close()
        return data

    def get_file(self, tax_id, prefix):
        db = get_db()
        query = """
        MATCH (s:Species {tax_id: $tax_id})-[]-(n:File {type: $prefix }) return n
        """
        data = db.run(query, tax_id=tax_id, prefix=prefix).data()
        db.close()
        return data

    def getSpecies(self):
        db = get_db()
        query = """
        MATCH (n:Species)-[]-(k:kingdom) where k.name in $kingdom
        RETURN distinct(n) as species ORDER BY n.name
        """
        data = db.run(query, kingdom=self.phyClass).data()
        db.close()
        return data

    def upload_annotation(self, tax_id, df):
        db = get_db()

        query = '''UNWIND $data as line
                   MERGE (g:gene { transcriptName: line[0], tax_id:toString($tax_id)})
                   SET g.peptideName = line[1]
                   SET g.locusName = line[2]
                   SET g.name = line[0]
                   SET g.function = line[2]
                   '''
        temp = df[['transcriptName', 'peptideName', 'locusName']].values.tolist()
        db.run(query, data=temp, tax_id=tax_id)
        db.close()
        return 'success'

    def speciesAncestors(self, tax_id):
        db = get_db()
        query = """
        MATCH (n: Taxonomy {tax_id: $tax_id })-[:IS_A*1..]->(p)
        WHERE NOT p.name = "root"
        RETURN n as species,collect(p) as ancestors
        """  # change is a to child_of
        # WHERE n.function =~ '(?i).*queryString*.'
        data = db.run(query, tax_id=tax_id)
        db.close()
        return data

    def genes_by_name(self, names, tax_id=None):
        if not names:
            return []
        db = get_db()
        data = db.run("""
        MATCH (g:gene) WHERE g.name IN $names AND ($tax_id IS NULL OR g.tax_id = $tax_id)
        RETURN g.name AS name, g.function AS function, g.species AS species, g.orthologs AS orthologs
        LIMIT 1000
        """, names=names, tax_id=str(tax_id) if tax_id else None).values()
        db.close()
        return data

    def query(self, tax_id, query_text):
        db = get_db()
        query_text = "tax_id:" + lucene_escape(tax_id) + " AND " + lucene_escape(query_text) + "*"
        data = db.run("""
        CALL db.index.fulltext.queryNodes("accession_fulltext", $query_text)
        YIELD node, score
        RETURN node.name as name, node.function as description, node.species as species, node.orthologs as orthologs, node.transcriptName as transcriptName, node.peptideName as peptideName, score order by score asc LIMIT 30
        """,  query_text=query_text).data()

        db.close()
        data = data
        return data

    def speciesProfile(self, tax_id):
        db = get_db()
        data = db.run("""
        MATCH (s:Species {tax_id: $tax_id })
        RETURN s as species""", tax_id=str(tax_id)).data()
        log.debug("%s", data)
        x = data
        x = [p for p in x]
        try:
            x = x[0][1]
        except:
            x = "No information"
        result = {"species": data[0]["species"], "taxonomy": x}

        return result

    def speciesGoInfo(self, taxId):
        db = get_db()
        query = """
        MATCH (n:gene)-[:annotated_with]-(r)
        WHERE n.Species = toString($taxId)
        return distinct(r.namespace) as name,count(r.namespace) as count
        """
        data = db.run(query, taxId=int(self.taxId)).data()
        db.close()
        return data

    def numGenes(self, taxId):
        db = get_db()
        query = """
        MATCH (g:gene {tax_id: $taxId}) RETURN  count(*)
        """
        nodes = db.run(query, taxId=int(self.taxId)).data()
        query2 = """
        MATCH (g:gene {tax_id: $taxId})
        WHERE NOT g.orthologs = 'NO_GROUP'
        RETURN  count(*)
        """
        orthologs = db.run(query2, taxId=int(self.taxId)).data()
        db.close()
        return nodes, orthologs

    def examples(self, taxId):
        db = get_db()
        query = """
        MATCH (n:gene {tax_id: $taxId})--(:gene)  RETURN distinct(n) as gene limit 3
        """
        data = db.run(query, taxId=taxId).data()
        db.close()
        return data

    def numInteractions(self, taxId):
        db = get_db()
        query = """
        MATCH (n:gene {tax_id:$taxId})-[p:relationship]->() RETURN  count(p)
        """
        data = db.run(query, taxId=self.taxId).data()
        db.close()
        return data

    def get_sra(self, run):
        db = get_db()

        query = """
        MATCH (f:SRA {run_accession: $run } )
        RETURN f as data
        """
        data = db.run(query, run=str(run))
        data = [p[0] for p in data]
        # data = 'dev_stage':{p['dev_stage']} for p in data}
        # p = [i for i in data]['dev_stage'] experiment_title processed sample_accession run_accession
        db.close()
        return data

    def list_sra(self, tax_id, processed):
        db = get_db()
        if processed == False:  # all
        #                           MATCH (s:Species {tax_id: $tax_id })-[]-(f:SRA) WHERE not f.run_accession = "NO_RUN" and f.processed = False
            query = """
            MATCH (s:Species {tax_id: $tax_id })-[]-(f:SRA) WHERE f.processed = false AND not exists (f.run_accession)
            RETURN f as data
            """
        else:
            query = """
            MATCH (s:Species {tax_id: $tax_id })-[]-(f:SRA) WHERE not f.run_accession = "NO_RUN"
            RETURN f as data
            """
        query = """
        MATCH (s:Species {tax_id: $tax_id })-[]-(f:SRA) WHERE f.processed = false
        RETURN f as data
        """

        data = db.run(query, tax_id=str(tax_id))
        data = [p[0] for p in data]
        # data = 'dev_stage':{p['dev_stage']} for p in data}
        # p = [i for i in data]['dev_stage'] experiment_title processed sample_accession run_accession
        db.close()
        return data

    def add_sra_data(self, sra_elements):
        db = get_db()

        query = """
        UNWIND $sra_elements as line
        MERGE (f:SRA {id:toInteger( line[0]) } )
        SET f.experiment_alias = line[1], f.experiment_accession = line[2], f.experiment_title = line[3], f.library_layout = line[4], f.study_alias = line[5], f.study_accession = line[6], f.study_title = line[7], f.sample_alias = line[8], f.sample_accession = line[9], f.sample_title = line[10], f.sample_description = line[11], f.replicate = line[12], f.tissue =  line[13], f.dev_stage = line[14], f.attributes = line[15]
        SET f.filename = line[16]
        SET f.design_description = line[17]
        SET f.library_name = line[18]
        SET f.library_strategy = line[19]
        SET f.library_source = line[20]
        SET f.library_selection = line[21]
        set f.run_accession = line[22]
        """
        db.run(query, sra_elements=sra_elements)
        db.close()

    def processed_sra(self, sra_element, tax_id, path):
        db = get_db()

        query = """
        MATCH (n:SRA {id:toInteger($sra_element) } )
        MATCH (s:Species {tax_id: toString($tax_id)})
        MERGE (f:File {name: $sra_element, file_type:"SRA" , path: $path })
        MERGE (f)-[:ORIGINATE_FROM]->(n)
        MERGE (s)-[:HAS_FILE]-(f)
        SET n.processed = True;
        """
        db.run(query, sra_element=sra_element, tax_id=tax_id, path=path)
        db.close()

    def add_file(self, tax_id, file_name, file_type):
        db = get_db()
        query = """MATCH (s:Species {tax_id: $tax_id})
        MERGE (f:File {name: $file_name, file_type: $file_type })
        MERGE (s)-[:HAS_FILE]-(f)
        """
        db.run(query, tax_id=str(tax_id), file_name=file_name, file_type=file_type)
        db.close()

    def add_sra_id(self, tax_id, id_list):
        db = get_db()
        query = """MATCH (s:Species {tax_id: $tax_id })
        UNWIND $sra_list as sra_elements
        MERGE (f:SRA {id:toInteger(sra_elements)})
        MERGE (s)-[:HAS_DATA]-(f)
        ON CREATE SET f.processed = False;
        """
        db.run(query, tax_id=str(tax_id), sra_list=id_list)
        db.close()

    def sra_meta(self, tax_id):
        db = get_db()
        query = """MATCH (:Species {tax_id: $tax_id } )-[]-(s:SRA) WHERE s.experiment_accession IS NOT NULL return
        $tax_id as tax_id, s.sample_description as sample_description, s.experiment_alias as experiment_alias,
        s.experiment_title as experiment_title, s.experiment_accession as experiment_accession, s.tissue as tissue,
        s.sample_accession as sample_accession, s.dev_stage as dev_stage, s.study_title as study_title,
        s.sample_alias as sample_alias, s.study_alias as study_alias, s.sample_title as sample_title,
        s.study_accession as study_accession, s.attributes as attributes limit 10"""  # AND s.processed
        data = db.run(query, tax_id=tax_id)
        data = [p for p in data]
        db.close()
        return data

    def sra_nometa(self, tax_id):
        db = get_db()
        tax_id = str(tax_id)
        query = """MATCH (:Species {tax_id: $tax_id } )-[]-(s:SRA) WHERE s.experiment_accession IS NULL return collect(s.id)"""  # AND s.processed
        data = db.run(query, tax_id=tax_id)
        data = [p[0] for p in data]
        db.close()
        return data

    def sra_unprocessed(self, tax_id):
        db = get_db()
        query = """MATCH (:Species {tax_id: $tax_id } )-[]-(s:SRA) WHERE not s.processed = False return collect(s.id)"""  # AND s.processed = False
        data = db.run(query, tax_id=tax_id)
        data = [p[0] for p in data]
        db.close()
        return data


class Files:
    def add_file(self, tax_id, user, date, prefix, path, filename):
        db = get_db()
        query = """
        MATCH (s:Species {tax_id: $tax_id })
        MERGE (f:File {user: $user,type:$prefix, filename: $filename })
        SET f.date = $date
        SET f.path = $path
        MERGE (s)-[:HAS_FILE {type:$prefix}]-(f)
        """
        data = db.run(query, tax_id=str(tax_id), user=user, path=path,
                      date=date, filename=filename, prefix=prefix)
        db.close()

    def add_file_to_file(self, org_path, user, date, prefix, path, filename):
        db = get_db()
        query = """
        MATCH (s:File {path: $org_path })
        MERGE (f:File {user:$user,type:$prefix, filename: $filename })
        SET f.date = $date
        SET f.path = $path
        MERGE (s)-[:HAS_FILE {type:$prefix}]-(f)
        """
        data = db.run(query, org_path=org_path, user=user, path=path,
                      date=date, filename=filename, prefix=prefix)
        db.close()

    @staticmethod
    def get_files(prefix, tax_id=None):
        db = get_db()
        if prefix == "blastDB":
            query = """
            MATCH (s:Species)-[]-(n:File {type: $prefix }) return s as species, n as file order by s.name
            """
        else:
            query = """
            MATCH (s:Species {tax_id: $tax_id} )-[*..2]-(n:File {type: $prefix }) return s as species, n as file
            """
        data = db.run(query, prefix=prefix, tax_id=str(tax_id)).data()
        db.close()
        return data

    def get_file(self, tax_id, prefix):
        db = get_db()
        query = """
        MATCH (s:Species {tax_id: $tax_id })-[]-(n:File {type: $prefix }) return n
        """
        data = db.run(query, tax_id=str(tax_id), prefix=prefix).data()
        db.close()
        return data

    def delete(tax_id, user, date, prefix, path, filename):
        db = get_db()
        os.remove(path)
        query = """
        MATCH (f:File {date: $date, user:$user, path:$path,type:$prefix, filename: $filename })-[r]-()
        DELETE f,r
        """
        data = db.run(query, tax_id=tax_id, user=user, path=path,
                      date=date, filename=filename, prefix=prefix)
        db.close()
        flash('Deleted', "error")

    def list_files(tax_id):
        db = get_db()
        query = """
        MATCH (f:File)--(:Species {tax_id: toString($tax_id) })
        RETURN f as file
        """
        data = db.run(query, tax_id=tax_id)
        data = [i for i in data]
        db.close()
        return data


class SRA:
    def get_sra(tax_id):
        db = get_db()
        query = """MATCH (s:Species {tax_id: $tax_id })-[:HAS_DATA]-(f)
        RETURN f as sra_list"""
        data = db.run(query, tax_id=str(tax_id))
        data = [p for p in data]
        db.close()
        return data

    def add_id(tax_id, sra_list):
        db = get_db()
        query = """MATCH (s:Species {tax_id: tax_id })
        UNWIND $sra_list as sra_elements
        MERGE (f:SRA {id:sra_elements})
        MERGE (s)-[:HAS_DATA]-(f)
        ON CREATE SET f.processed = False;
        """
        db.run(query, tax_id=str(tax_id), sra_list=sra_list)
        db.close()


class Gene_n:
    def __init__(self, accession):
        self.accession = accession

    def getReactions(self):
        db = get_db()
        data = db.run("""
            MATCH (g:gene {name: $accession}  )-[]-(r:Reaction)-[:PART_OF_PATHWAY]-(p:Pathway)
            RETURN r.Reaction_id as reaction, collect([p.Pathway_name, p.Pathway_id]) as pathway
            """,  accession=self.accession)
        db.close()
        return data


class Gene:
    def __init__(self, geneId):
        self.geneId = geneId

    def getOneGene(self, user=None):
        db = get_db()
        if user:
            query = """MATCH (g:gene) WHERE g.name = $geneId
                    OPTIONAL MATCH (g)--(l {list_name:'Favorites'})--(u:User) WHERE u.email= $user
                    return g as gene, l as favorite"""
            data = db.run(query, geneId=self.geneId, user=user).data()
        else:
            query = """MATCH (g:gene) WHERE g.name = $geneId
                        return g as gene, 'favorite' as favorite"""
            data = db.run(query, geneId=self.geneId).data()
        if len(data)>0:
            if user:
                log.debug("%s %s", data[0]["gene"], data[0]["favorite"])
                return data[0]
            else:
                return data[0]
        else:
            return None

    def getDomains(self, tax_id):
        db = get_db()
        query = """
        MATCH (g:gene {transcriptName: $geneId, species:$tax_id})-[e:annotated_with]-(d:Domain)
        return d.DomainType as type, d.Accession as name,e.evalue as evalue, toInteger(e.start) as start, toInteger(e.stop) as end
        """
        data = db.run(query, geneId=self.geneId, tax_id=tax_id).data()
        db.close()
        return data

    def findAlternative(self, tax_id=None):
        """Genes whose accession, locus or transcript name contains the given id."""
        db = get_db()
        query = """
        MATCH (g:gene)
        WHERE ($tax_id IS NULL OR g.species = $tax_id)
          AND (g.name CONTAINS $geneId OR g.transcriptName CONTAINS $geneId OR g.locusName CONTAINS $geneId)
        RETURN g as gene
        LIMIT 10
        """
        data = db.run(query, geneId=self.geneId, tax_id=tax_id).data()
        db.close()
        return data

    def resolve_accession(self, tax_id):
        """Accession (g.name) for a locus or transcript name, if it identifies exactly one gene."""
        db = get_db()
        query = """
        MATCH (g:gene {species: $tax_id})
        WHERE g.transcriptName = $geneId OR g.locusName = $geneId
        RETURN DISTINCT g.name AS name
        LIMIT 2
        """
        data = db.run(query, geneId=self.geneId, tax_id=str(tax_id)).data()
        db.close()
        return data[0]["name"] if len(data) == 1 else None

    def getOrthologs(self):
        db = get_db()
        query = """
        MATCH (g:gene)-[]-(o:Ortholog)
        WHERE g.name = $geneId
        return o as ortholog
        """
        data = db.run(query, geneId=self.geneId).data()
        db.close()
        return data

    def setSummary(self, summary):
        db = get_db()
        query = """
        MATCH (n:gene)
        WHERE n.name = $geneId
        set n.summary = $summary
        """
        data = db.run(query, geneId=self.geneId, summary=summary).data()
        db.close()
        return data

    def getPublications(self):
        # query = """
        # MATCH (g:gene)-[]-(p:publication) where g.name= {geneId} with collect(p.pubmed_id) as citing_this_id, collect(p.pubmed_id) as citing_this_title, g.orthologs as orthologs
        # match (n:gene)-[]-(q:publication) where n.orthologs=orthologs and not q.pubmed_id in citing_this_id return citing_this_id, collect(q.pubmed_id) as citing_family_id, collect(q.title) as citing_family_title
        db = get_db()
        data = db.run("""
        MATCH (g:gene {transcriptName:$transcriptName})-[]-(p:publication)
        with collect([p.pubmed_id,p.year, p.title,"citing_gene"]) as citing_this, collect(p.pubmed_id) as citing_this_id, g.orthologs as orthologs
        match (n:gene)-[]-(q:publication) where n.orthologs=orthologs and not q.pubmed_id in citing_this_id
        with citing_this+collect(distinct([q.pubmed_id,q.year, q.title,"citing_family"])) as citing
        unwind citing as citing_this
        return citing_this
        """, transcriptName=self.geneId).data()
        db.close()
        data = [p for p in data]
        return data

    def getGO(self, tax_id=None):
        """GO terms of a transcript; tax_id narrows the lookup when the name is ambiguous."""
        db = get_db()
        data = db.run("""
        MATCH (n:gene {transcriptName:$transcriptName})-[r:annotated_with]-(o:Ontology)
        WHERE $tax_id IS NULL OR n.species = $tax_id
        RETURN o as ontology,r.evidence_code as evidence
        """, transcriptName=self.geneId, tax_id=str(tax_id) if tax_id else None)
        data = [p for p in data]
        db.close()
        return data

    def findNeighbors(self):
        db = get_db()
        data = db.run("""
            MATCH (n:gene )-[p:relationship]-(b:gene)
            WHERE n.name = $accession AND p.rel_type="coexpression"
            RETURN b.name as name, b.function as function, b.orthologs as ortholog, b.species as species, p.method as edge_method, p.rel_type as edge_type, p.value as value order by value ASC
        """,  accession=self.geneId)
        data = [p for p in data]

        db.close()
        return data

        # query = """
        # MATCH (n:gene)-[p:relationship]-(b:gene)
        # WHERE UPPER(n.name) = UPPER({geneId}) AND p.rel_type="coexpression"
        # RETURN b.name as name, b.function as function, b.orthologs as ortholog, b.species as species, p.method as edge_method, p.rel_type as edge_type, p.value as value order by value ASC
        # """
        # MATCH (n:gene { name: geneId } )-[p:pearson]-(b:gene) RETURN n.name,b.name as Name, p.value as edge
        # MATCH (n:Pathogenic)--(a:gene {name:"KIS70346"})--(b:gene)--(o:Ortholog)
        # with a, collect(o.name) as nOrtho
        # MATCH (a)--(:Ortholog)--(b:gene)--(c:gene)--(p:Ortholog)
        # return a,b, apoc.coll.intersection(nOrtho, collect(p.name)) order by length(apoc.coll.intersection(nOrtho, collect(p.name))) DESC LIMIT 10

    def findSimilar(self, min_value=0.1, limit=200):
        """Genes in the same ortholog group whose neighbours share >1 ortholog group with ours."""
        db = get_db()
        query = """
         MATCH (g1:gene {name: $geneId}) WHERE NOT g1.orthologs IN $no_group
         MATCH (g1)-[r:relationship]-(f:gene)
         WHERE toFloat(r.value) > $min_value AND NOT f.orthologs IN $no_group
         WITH g1, collect(DISTINCT f.orthologs) AS neighborOrthologs
         MATCH (:Ortholog {name: g1.orthologs})<-[:belongs_to]-(g2:gene)
         WHERE g2 <> g1 AND g2.orthologs = g1.orthologs
         MATCH (g2)-[r2:relationship]-(f2:gene)
         WHERE f2.orthologs IN neighborOrthologs AND toFloat(r2.value) > $min_value
         WITH g2, count(DISTINCT f2.orthologs) AS shared
         WHERE shared > 1
         WITH g2, shared ORDER BY shared DESC LIMIT $limit
         CALL {
             WITH g2
             MATCH (g2)-[r3:relationship]-(f3:gene) WHERE toFloat(r3.value) > $min_value
             RETURN count(DISTINCT f3.orthologs) AS ortho
         }
         OPTIONAL MATCH (s:Species {tax_id: g2.tax_id})
         RETURN g2 AS gene, s.name AS species, ortho, shared
         ORDER BY shared DESC
         """
        data = db.run(query, geneId=self.geneId, min_value=min_value, limit=limit,
                      no_group=['NONE', 'NO_GROUP', '']).data()
        db.close()
        return data

    def findManyNeighbors(self, tax_id, k=30, hops=1):
        """Network around this transcript: its k strongest neighbours and the edges among them."""
        return gene_subgraph([self.geneId], tax_id=tax_id, k=k, hops=hops)


class Domain:
    def __init__(self, domain):
        self.domain = domain
        self.phyClass = current_app.config["DATABASE_KINGDOM"]

    def findDomain(self):
        db = get_db()
        query = """
        MATCH (s:Species)-[]-(k:kingdom) where k.name in $kingdom
        WITH collect(toString(s.tax_id)) as tax_collect
        MATCH (g:gene)-[]-(d:Domain)
        WHERE d.Accession = $domain and g.tax_id in tax_collect
        MATCH (s:Species) where s.tax_id=g.tax_id
        return g.name as name, g.tax_id as species, s.name as species_name,g.function as function
        """
        data = db.run(query, domain=self.domain, kingdom=self.phyClass)
        return data

    def findDomainNeighbors(self):
        db = get_db()

        query = """
        MATCH (s:Species)-[]-(k:kingdom) where k.name in $kingdom
        WITH collect(toString(s.tax_id)) as tax_collect
        MATCH (d:Domain {Accession: $domain})-[]-(g:gene)-[:relationship]-(p:gene)-[]-(u:Domain)
        WHERE g.tax_id in tax_collect AND u <> d
        with count(*) as count, u.Accession as orthologs, COLLECT(DISTINCT(p.tax_id)) as species
        where count>1
        return count,orthologs, species ORDER BY count DESC
        """
        data = db.run(query, domain=self.domain, kingdom=self.phyClass).data()
        db.close()
        return data

    def domainStats(self):
        db = get_db()
        query = """
        MATCH (s:Species)-[]-(k:kingdom) where k.name in $kingdom
        WITH collect(toString(s.tax_id)) as tax_collect

        match (g:gene)-[]-(d:Domain) where d.Accession=$domain and g.tax_id in tax_collect
        WITH count(g) as count,g.tax_id as species
        MATCH (s:species) where toInteger(s.tax_id) in species
        return count,species,s.name as name
        """

        data = db.run(query, domain=self.domain, kingdom=self.phyClass)
        db.close()
        return data

    def cited_by(self):
        db = get_db()
        query = """
        MATCH (s:Species)-[]-(k:kingdom) where k.name in $kingdom
        WITH collect(toString(s.tax_id)) as tax_collect

        match (d:Domain)-[]-(g:gene)-[cited_by]-(j:publication) where d.Accession=$domain and g.tax_id in tax_collect
        return distinct(j) as publications
        """
        data = db.run(query, domain=self.domain, kingdom=self.phyClass)
        db.close()
        return data

class Ortholog:
    def __init__(self, ortho):
        self.ortho = ortho
        self.phyClass = current_app.config["DATABASE_KINGDOM"]

    def findOrthologs(self):
        db = get_db()
        query = """
        MATCH (s:Species)-[]-(k:kingdom) where k.name in $kingdom
        WITH collect(toString(s.tax_id)) as tax_collect
        MATCH (g:gene)-[r]-(o:Ortholog {name: $ortho }) WHERE g.tax_id in tax_collect
        MATCH (s:Species) where s.tax_id = g.tax_id
        return g.name as name, g.tax_id as species, s.name as species_name,g.function as function, r as evidence
        """
        data = db.run(query, ortho=self.ortho, kingdom=self.phyClass)
        data = [p for p in data]
        db.close()
        return data

    MEMBER_PAGE_MAX = 500
    _taxid_cache = {}

    def _taxids(self):
        """Tax ids of the species in this deployment's kingdoms (cached per process)."""
        key = tuple(self.phyClass)
        if key not in Ortholog._taxid_cache:
            db = get_db()
            rows = db.run("MATCH (s:Species)-[]-(k:kingdom) WHERE k.name IN $kingdom "
                          "RETURN DISTINCT toString(s.tax_id) AS t", kingdom=list(self.phyClass)).data()
            db.close()
            Ortholog._taxid_cache[key] = [r["t"] for r in rows]
        return Ortholog._taxid_cache[key]

    def members(self, start=0, length=500, search=""):
        """One page of the group's genes, optionally filtered by a search term.

        Returns (total, filtered, rows). The search matches gene name, function
        and species name, case-insensitively.
        """
        start = max(0, int(start))
        length = max(1, min(int(length), self.MEMBER_PAGE_MAX))
        q = (search or "").strip().lower()
        params = {"ortho": self.ortho, "taxids": self._taxids(), "q": q}
        match = "MATCH (o:Ortholog {name: $ortho})-[:belongs_to]-(g:gene) WHERE g.tax_id IN $taxids"
        condition = ""
        if q:
            condition = (" AND (toLower(g.name) CONTAINS $q OR toLower(coalesce(g.function, '')) CONTAINS $q"
                         " OR toLower(coalesce(g.species_name, '')) CONTAINS $q)")
        db = get_db()
        total = db.run(match + " RETURN count(g) AS c", **params).single()["c"]
        filtered = db.run(match + condition + " RETURN count(g) AS c", **params).single()["c"] if q else total
        rows = db.run(match + condition +
                      " RETURN g.name AS accession, g.tax_id AS taxId, g.species_name AS species,"
                      " g.function AS name ORDER BY species, accession SKIP $skip LIMIT $limit",
                      skip=start, limit=length, **params).data()
        db.close()
        return total, filtered, rows

    def species_counts(self):
        db = get_db()
        rows = db.run("MATCH (o:Ortholog {name: $ortho})-[:belongs_to]-(g:gene) WHERE g.tax_id IN $taxids "
                      "RETURN g.tax_id AS taxId, g.species_name AS species, count(*) AS count ORDER BY count DESC",
                      ortho=self.ortho, taxids=self._taxids()).data()
        db.close()
        return rows

    def neighbors_page(self, start=0, length=500, search=""):
        """Co-occurring orthologs, paged. The full aggregate is cached for an hour."""
        from app import cache
        key = "ortho_neighbors:" + self.ortho
        rows = cache.get(key)
        if rows is None:
            rows = [{"count": p["count"], "orthologs": p["orthologs"]} for p in self.findOrthologNeighbors()]
            cache.set(key, rows, timeout=3600)
        q = (search or "").strip().lower()
        filtered = [r for r in rows if q in r["orthologs"].lower()] if q else rows
        start = max(0, int(start))
        length = max(1, min(int(length), self.MEMBER_PAGE_MAX))
        return len(rows), len(filtered), filtered[start:start + length]

    def findOrthologNeighbors(self):
        db = get_db()
        query = """
        MATCH (s:Species)-[]-(k:kingdom) where k.name in $kingdom
        WITH collect(toString(s.tax_id)) as tax_collect
        MATCH (o:Ortholog {name: $ortho })-[:belongs_to]-(g:gene)-[:relationship]-(p:gene)
        WHERE g.tax_id in tax_collect AND NOT p.orthologs IN ['NONE', 'NO_GROUP', ''] AND p.orthologs <> $ortho
        with count(*) as count, p.orthologs as orthologs, COLLECT(DISTINCT(p.tax_id)) as species
        where count>1
        return count,orthologs, species ORDER BY count DESC
        """
        data = db.run(query, ortho=self.ortho, kingdom=self.phyClass)
        data = [p for p in data]
        db.close()

        return data

    def orthoStats(self):
        db = get_db()
        query = """
        MATCH (s:Species)-[]-(k:kingdom) where k.name in $kingdom
        WITH collect(s.tax_id) as tax_collect

        match (g:gene) where g.orthologs= $ortho and g.tax_id in tax_collect
        WITH count(g) as count,g.tax_id as species
        MATCH (s:Species) where s.tax_id in species
        return count,species,s.name as name
        """
        data = db.run(query, ortho=self.ortho, kingdom=self.phyClass)
        db.close()
        return data

    def orthoSequences(self):
        db = get_db()

        query = """
        MATCH (s:Species)-[]-(k:kingdom) where k.name in $kingdom
        WITH collect(s.tax_id) as tax_collect

        match (g:gene) where g.orthologs= $ortho and g.tax_id in tax_collect
            return g.name as name,g.peptide as sequence
        """
        data = db.run(query, ortho=self.ortho, kingdom=self.phyClass)
        return data

    def go_terms(self):
        db = get_db()
        query = """
        MATCH (s:Species)-[]-(k:kingdom) where k.name in $kingdom
        WITH collect(s.tax_id) as tax_collect
        match(O:Ortholog {name: $ortho })-[]-(g:gene)-[]-(r:Ontology) WHERE g.tax_id in tax_collect
        return r as Ontology, count(r) as count order by count(r) desc """
        data = db.run(query, ortho=self.ortho, kingdom=self.phyClass)
        db.close()

        return data

    def cited_by(self):
        db = get_db()
        query = """
        MATCH (s:Species)-[]-(k:kingdom) where k.name in $kingdom
        WITH collect(toString(s.tax_id)) as tax_collect
        match (o:Ortholog {name: $ortho})-[]-(g:gene)-[cited_by]-(j:publication) WHERE g.tax_id in tax_collect
        return distinct(j) as publications, collect(g.name) as gene
        """
        data = db.run(query, ortho=self.ortho, kingdom=self.phyClass)
        data = [p for p in data]
        db.close()
        return data


class publications:
    def __init__(self, pubmed):
        self.pubmed = pubmed
        self.phyClass = current_app.config["DATABASE_KINGDOM"]

    def getPublication(self):
        db = get_db()
        query = """
        MATCH (p:publication) WHERE p.pubmed_id=$pubmed or p.doi= $pubmed return p
        """
        data = db.run(query, pubmed=self.pubmed)
        data = [p for p in data]
        db.close()
        return data

    def getGenes(self):
        db = get_db()
        query = """
        MATCH (s:Species)-[]-(k:kingdom) where k.name in $kingdom
        WITH collect(toString(s.tax_id)) as tax_collect

        MATCH (p:publication)-[]-(g:gene) WHERE p.pubmed_id=$pubmed AND g.tax_id in tax_collect return g as genes limit 30
        """
        data = db.run(query, pubmed=self.pubmed, kingdom=self.phyClass)
        data = [p for p in data]
        db.close()
        return data


class Ontology:

    def __init__(self, goId):
        self.goId = goId

    def getOntoTerm(self):
        db = get_db()
        data = db.run("""MATCH (o:Ontology) WHERE o.name = $goId RETURN o as ontology""",
                      goId=self.goId).data()
        db.close()
        return data

    def getAncestors(self):
        """GO terms in self.goId plus all their ancestors, with the is_a/part_of edges among them.

        Edges are returned as [parent, child] pairs.
        """
        db = get_db()
        query = """
        MATCH (n:Ontology) WHERE n.name IN $goId
        MATCH (n)-[:rel*0..]->(o:Ontology)
        WITH collect(DISTINCT o) AS nodes
        UNWIND nodes AS child
        OPTIONAL MATCH (child)-[:rel]->(parent:Ontology) WHERE parent IN nodes
        WITH nodes, collect(CASE WHEN parent IS NULL THEN null ELSE [parent, child] END) AS edges
        RETURN nodes, edges
        """
        data = db.run(query, goId=list(self.goId)).data()
        db.close()
        if not data:
            return {"nodes": [], "edges": []}
        return {"nodes": [dict(n) for n in data[0]["nodes"]],
                "edges": [[dict(a), dict(b)] for a, b in data[0]["edges"]]}

    def getGenes(self):
        db = get_db()
        query = """
        MATCH (n:Ontology { name: $goId })-[r:annotated_with]-(g:gene)
        MATCH(s:Species) where s.tax_id=g.tax_id
        RETURN g.name as name,s.name as species, s.tax_id as tax_id, g.function as function LIMIT 20
        """
        data = db.run(query, goId=self.goId)
        data = [{"name": p[0], "species":p[1], "tax_id":p[2], "function":p[3]} for p in data]

        db.close()
        return data


class align:
    def __init__(self, geneList):
        self.geneList = geneList

    def alignGenes(self):
        """Networks of the given genes, grouped per species, with ortholog groups linked across species."""
        db = get_db()
        query = """
        match (g:gene)-[r:relationship]-(p:gene) where g.name in $geneList AND NOT p.orthologs IN $no_group
        with collect(distinct([startNode(r).tax_id,endNode(r).tax_id])) as tax_id,
        [startNode(r).orthologs,endNode(r).orthologs] as ortho,
        collect([startNode(r), endNode(r), r.rel_type, r.method, r.value]) as edge,
        max(toFloat(r.value)) as n
        WHERE size(tax_id)>1 OR n>0.01
        return edge, ortho, n, size(tax_id), tax_id as species order by size(tax_id) DESC
        """
        data = db.run(query, geneList=list(self.geneList), no_group=sorted(
            x for x in generate_network.NO_ORTHOLOG_GROUP if x)).data()
        db.close()

        query_ids = {str(g).upper() for g in self.geneList}
        nodes, species, edges = {}, {}, []
        seen_edges = set()
        orthoDic = defaultdict(set)

        def add_node(gene):
            name = gene["name"]
            if name in nodes:
                return
            sp = gene.get("species") or gene.get("tax_id")
            parent = "species:%s" % sp
            species.setdefault(parent, gene.get("species_name") or sp)
            if gene.get("orthologs") not in generate_network.NO_ORTHOLOG_GROUP:
                orthoDic[gene["orthologs"]].add(name)
            nodes[name] = {'data': {'id': name, 'parent': parent, 'name': name,
                                    'label': generate_network.short_label(name, gene.get('function')),
                                    'function': gene.get('function') or '',
                                    'species': sp, 'ortholog': gene.get('orthologs'),
                                    'faveColor': generate_network.QUERY_COLOR if name.upper() in query_ids
                                    else '#33cc33',
                                    'faveShape': 'ellipse',
                                    'href': generate_network.gene_url(sp, name)},
                           'classes': 'multiline-auto'}

        for record in data:
            for a, b, rel_type, method, value in record["edge"]:
                add_node(a)
                add_node(b)
                key = (min(a["name"], b["name"]), max(a["name"], b["name"]), rel_type, method)
                if key in seen_edges:
                    continue
                seen_edges.add(key)
                edges.append({'data': {'source': a["name"], 'target': b["name"],
                                       'rel_type': rel_type, 'method': method, 'value': value,
                                       'faveColor': generate_network.EDGE_COLORS.get(
                                           rel_type, generate_network.DEFAULT_EDGE_COLOR),
                                       'faveLine': 'solid', 'strength': 3}})

        for ortho, members in orthoDic.items():
            members = sorted(members)
            for x in range(len(members)):
                for y in range(x + 1, len(members)):
                    # only align across species; same-species paralogs would form a hairball
                    if nodes[members[x]]['data']['species'] == nodes[members[y]]['data']['species']:
                        continue
                    edges.append({'data': {'source': members[x], 'target': members[y],
                                           'rel_type': 'ortholog', 'method': ortho,
                                           'faveColor': generate_network.ORTHOLOG_EDGE_COLOR,
                                           'faveLine': 'dashed', 'strength': 2}})

        species_nodes = [{'data': {'id': sid, 'name': label, 'label': label,
                                   'faveColor': '#EEEEEE', 'faveShape': 'roundrectangle'},
                          'classes': 'species'} for sid, label in species.items()]
        return {'nodes': species_nodes + list(nodes.values()), 'edges': edges}


class Pathway:
    def __init__(self, pw_id):
        self.pw_id = pw_id

    def get_pw(self):
        db = get_db()
        query = """
        match (p:Pathway {Pathway_id:$pw_id}) return p as pathway
        """
        data = db.run(query, pw_id=self.pw_id)
        data = [p for p in data]
        db.close()

        return data[0]["pathway"]

    def get_members(self):
        db = get_db()
        query = """
        MATCH (p:Pathway {Pathway_id: $pw_id})-[]-(r)-[]-(g:gene)-[]-(o:Ortholog)
        RETURN r AS reaction, collect(distinct(g.name)) AS genes
        """
        data = db.run(query, pw_id=self.pw_id)
        data = [p for p in data]
        db.close()
        return data


class bulk:
    def __init__(self, geneList, tax_id=None):
        self.geneList = geneList
        self.tax_id = tax_id

    def getSpeciesGenes(self):
        db = get_db()
        query = """
        match (g:gene) where g.name in $geneList
        return o, count(o), p.counts
        """
        data = db.run(query, geneList=self.geneList)
        db.close()
        return data

    def getGeneCount(self):
        db = get_db()

        # query = """
        # match (g:gene {tax_id: $tax_id}) where g.locusName in $geneList
        # with g.tax_id as sp, count(g.tax_id) as counts order by counts desc limit 1
        query = """
        match (s:Species {tax_id:$tax_id})
        return toInteger(s.total_transcripts) as total_transcripts
        """
        data = db.run(query, geneList=self.geneList, tax_id=str(self.tax_id)).data()
        db.close()
        return data

    def getGO(self):
        db = get_db()
        query = """
        match (g:gene)-[]-(o:Ontology)-[p:species_go]-(s:Species) where g.transcriptName in $geneList and s.tax_id=g.tax_id
        return o, count(o), p.value
        """
        data = db.run(query, geneList=self.geneList, tax_id=self.tax_id)
        data = [p for p in data]
        db.close()
        return data

    def getNetwork(self, k=10, max_nodes=200):
        """Network of the gene list: each gene's k strongest neighbours and all edges among them."""
        return gene_subgraph(self.geneList, tax_id=self.tax_id, k=k, max_nodes=max_nodes)

    def infer_tax_id(self):
        """Species of the first gene in the list that exists (for callers without a tax_id)."""
        db = get_db()
        query = """
        MATCH (g:gene) WHERE g.transcriptName IN $names OR g.locusName IN $names OR g.name IN $names
        RETURN g.species AS tax_id LIMIT 1
        """
        data = db.run(query, names=_gene_name_variants(self.geneList)).data()
        db.close()
        return data[0]["tax_id"] if data else None


class data_upload:
    def __init__(self, tax_id):
        self.tax_id = tax_id

    def upload_network2neo(self, network, network_type):
        db = get_db()
        db.run("""
               UNWIND $batch as row
               MERGE (s:gene {transcriptName:row.source})
               MERGE (t:gene {transcriptName:row.target})
               MERGE (s)-[:cofunction {edge_type:$network_type}]-(t)
               """, batch=network, network_type=network_type)
        db.close()

    def upload_e2p2(self, data, version):
        db = get_db()
        db.run("""UNWIND $batch as row
                MERGE (s:gene {peptideName:row[0], tax_id: $tax_id } )
                MERGE (r:Reaction {name: row[1]} )
                MERGE (s)-[:IN_REACTION {method:'E2P2', version: $version}]-(r)""", tax_id=self.tax_id, batch=data, version=version)
        db.close()

    def e2p2(self):
        e2p2 = glob.glob(basedir+str(self.tax_id)+"/tmp/*orxn.pf")
        for i in e2p2:
            count = 0
            tmp = []
            data = open(i)
            for line in data:
                if "//" in line:
                    count = 0
                if 'ID' in line:
                    accession = line.split("\t")[1]
                if "METACYC" in line:
                    tmp.append([accession, line.split("\t")[1]])
            data_upload(self.tax_id).upload_e2p2(tmp, "3.1")


class genelist:
    def __init__(self, user_id):

        self.user_id = user_id

    def create(self, list_name):
        db = get_db()
        db.run("""
        MERGE (u:User {email:$user_id})
        CREATE (l:List {list_name:$list_name, list_id:$list_name})
        MERGE (u)-[:OWNER_OF]-(l)
        MERGE (u)-[:CREATOR]-(l)
        """, user_id=self.user_id, list_name=list_name)
        db.close()
        return "Created list " + list_name

    def getlists(self):
        db = get_db()
        data = db.run("""
        MATCH (u:User {email:$user_id})-[]-(l:List)
        OPTIONAL MATCH (l)--(g:gene)
        RETURN ID(l) as list_id, l.list_name as list_name, count(g) as genes
        """, user_id=self.user_id)
        db.close()
        return data

    def view(self, list_id):
        db = get_db()

        query = """
        MATCH (u:User {email:$user_id})--(l:List) WHERE l.list_id = $list_id
        OPTIONAL MATCH (l)--(g:gene)
        RETURN l.list_name as list_name, collect(g) as genes"""

        data = db.run(query, user_id=self.user_id, list_id=list_id)
        data = [p for p in data]

        tmp = [dict(p) for p in data[0][1]]
        tmp_name = data[0][0]
        export = {"name": tmp_name, "data": tmp}
        db.close()
        return export

    def add_to(self, list_name, tax_id, gene_list):
        db = get_db()
        data = db.run("""
        UNWIND $gene_list as gene_name
        MATCH (g:gene) WHERE g.name = gene_name and g.tax_id = $tax_id
        MERGE (u:User {email:$user_id})
        MERGE (l:List {list_name:$list_name, created_by:$user_id})
        MERGE (u)-[:USER_LIST]-(l)
        MERGE (l)-[:IN_LIST]-(g)
        """, user_id=self.user_id, list_name=list_name, gene_list=gene_list, tax_id=tax_id)
        db.close()
        # RETURN g.name
        if data == None:
            return "Something went wrong"
        else:
            return "Successfully added"

    def delete_from(self, list_name, tax_id,  accession):
        db = get_db()
        data = db.run("""
        MATCH (g:gene {name:$accession})-[edge]-(l:List {list_id:$list_name})--(u:User {email:$user_id})
        DELETE edge
        """, user_id=self.user_id, list_name=list_name, accession=accession)
        log.debug("%s", data)
        db.close()
        # RETURN g.name

    def delete(self, list_name):
        db = get_db()
        db.run("""
        MATCH (l:List {list_name:$list_name, created_by:$user_id})
        DETACH DELETE l
        """, list_name=list_name, user_id=self.user_id)
        db.close()
        return "Deleted list " + list_name


class api_query:
    def __init__(self, queryString):
        self.queryString = queryString

    def query_ontology(self):
        db = get_db()
        query = """
        CALL db.index.fulltext.queryNodes("Ontology_fulltext", "cell wall") YIELD node, score
        RETURN node.namespace as namespace, node.name as name, node.function as function, score ORDER BY score DESC LIMIT 5
        """
        data = db.run(query, queryString=self.queryString)
        data = [p for p in data]
        db.close()

        return data

    def query_genelist(self, queryString):
        db = get_db()
        query = """
        MATCH (n:gene) where n.name in $queryString
        OPTIONAL MATCH (n:gene)-[]-(d:Domain)
        OPTIONAL MATCH (n:gene)-[]-(l:location) return
        n.name as Source, n.function as function, length(n.peptide) as Length, CASE WHEN n.tf IS NULL THEN false ELSE true END as TF, collect(distinct(d.Accession)) as domain, collect(distinct(l.name)) as location
        """
        data = db.run(query, queryString=queryString)
        export = []
        for p in data:
            export.append({"accession": p[0], "function": p[1],
                           "length": p[2], "tf": p[3], "domain": p[4], "location": p[5]})
        # data = [("Accession":p[0],) for p in data]
        db.close()

        return export

    def query_gene(self, querySpecies):
        db = get_db()

        query = """
        MATCH (n: gene)
        WHERE (lower(n.function) contains $queryString OR lower(n.uniprot) =~ $queryString OR lower(n.name) =~ $queryString) and n.tax_id = $querySpecies
        RETURN n.name as name, n.function as function, n.interpro as interpro, n.species as species, n.orthologs as orthologs LIMIT 10
        """
        # WHERE n.function =~ '(?i).*queryString*.'

        data = db.run(query, queryString=self.queryString.lower(),
                      querySpecies=querySpecies).data()
        db.close()

        return data
