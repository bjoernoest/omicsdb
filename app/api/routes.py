# -*- coding: utf-8 -*-
from flask import Blueprint, render_template, current_app, jsonify, Response, request
from flask_restx import Api, Resource, Namespace
from app import cache, db
from app.api import api_app
from app.models import Species, Domain, Gene, Ortholog, expressioninfo, expression, bulk, Gene_n, api_query, genelist, Expression, Ontology
from flask_security import current_user

from sqlalchemy import func
import numpy as np
import pandas as pd
import os
import sys
import json
import string
import tempfile
import subprocess
import glob
import operator
import scipy.stats
from flask import current_app

from pysam import FastaFile
from app.utils.seqfiles import fasta_path, SequenceFileError
from app.utils.go_enrichment import go_enrichment_rows

from collections import defaultdict

import logging
log = logging.getLogger(__name__)

api = Api(api_app, version='1.0', title='OmicsDB Basic API',
          description='Basic extraction of OmicsDB info',
          )


go = Namespace('ontology', description='Ontology')


@go.route('/get_genes/<id>')
@go.param('id', 'The Ontology ID')
@go.response(404, 'Ontolgoy not found')
class Cat(Resource):
    @go.doc('get_ontology')
    def get(self, id):
        '''Fetch all genes with a given ontology'''
        genes = Ontology(id).getGenes()
        export = {"data": genes}
        return export
        api.abort(404)

@go.route('/get_ontology/<id>')
@go.param('id', 'The Ontology ID')
@go.response(404, 'Ontolgoy not found')
class Cat(Resource):
    @go.doc('get_ontology')
    def get(self, id):
        '''Get all ancestors of a given GO'''
        log.debug("%s", id)
        goAncestor = Ontology([id]).getAncestors()
        log.debug("%s", goAncestor)

        return goAncestor
        api.abort(404)

api.add_namespace(go)


class db_kingdom(Resource):
    def get(self):
        return current_app.config["DATABASE_KINGDOM"]


api.add_resource(db_kingdom,  '/db_kingdom')


class getAllSpecies(Resource):
    @cache.cached(query_string=True)
    def get(self):
        data = Species().getSpecies()
        tmp = []
        for i in data:
            dicto = {}
            for j in i["species"]:
                dicto[j] = i["species"][j]
            tmp.append(dicto)

        data = {"data": tmp}
        return data


api.add_resource(getAllSpecies, '/species')


class getSingleSpecies(Resource):
    # @cache.cached(query_string=True)
    def get(self, id):
        data = Species().speciesProfile(id)
        return data


api.add_resource(getSingleSpecies, '/species/<string:id>/')


@api.route('/gene/<string:tax_id>/<string:accession>/ontology')
class geneGetGo(Resource):
    @cache.cached(query_string=True)
    def get(self, tax_id, accession):
        data = Gene(accession).getGO(tax_id)
        result = []
        for i in data:
            result.append(
                {"namespace": i[0]["namespace"], "name": i[0]["name"], "function": i[0]["function"], "evidence": i[1]})

        export = {"data": result}
        return export


api.add_resource(geneGetGo, '/gene/go/<string:tax_id>/<string:accession>')


@api.route('/ontology/<string:query>')
class ontology_text(Resource):
    # @cache.cached(query=True)
    def get(self, query):
        data = api_query(query).query_ontology()
        result = []
        for i in data:
            result.append(
                {"namespace": i["namespace"], "name": i["name"], "function": i["function"]})

        return result


api.add_resource(ontology_text, '/ontology/<string:query>')


@api.route('/gene/<string:tax_id>/<string:accession>/<string:seq_type>')
class sequence(Resource):
    def get(self, tax_id, accession, seq_type):
        try:
            with FastaFile(fasta_path(tax_id, seq_type)) as fasta:
                if accession not in fasta.references:
                    return {"message": "Accession %s not found" % accession}, 404
                return fasta.fetch(accession)
        except SequenceFileError as e:
            return {"message": e.message}, e.status
        except OSError as e:
            current_app.logger.error("Reading %s sequence for %s failed: %s", seq_type, tax_id, e)
            return {"message": "Could not read the sequence file"}, 500

api.add_resource(sequence,  '/gene/<string:tax_id>/<string:accession>/<string:seq_type>')


@api.route('/<string:tax_id>/seqout/<string:seq_type>/<string:accession>')
class sequences(Resource):
    def get(self, tax_id, accession, seq_type):
        accessions = [a for a in accession.split(",") if a]
        try:
            with FastaFile(fasta_path(tax_id, seq_type)) as fasta:
                known = set(fasta.references)
                missing = [a for a in accessions if a not in known]
                if missing:
                    return {"message": "Accession(s) not found: %s" % ", ".join(missing)}, 404
                lines = []
                for acc in accessions:
                    lines.append(">" + acc)
                    lines.append(fasta.fetch(acc))
                return "\n".join(lines)
        except SequenceFileError as e:
            return {"message": e.message}, e.status
        except OSError as e:
            current_app.logger.error("Reading %s sequences for %s failed: %s", seq_type, tax_id, e)
            return {"message": "Could not read the sequence file"}, 500

api.add_resource(sequences,  '/<string:tax_id>/seqout/<string:seq_type>/<string:accession>/')


@api.route('/gene/<string:tax_id>/<string:accession>/orthologs')
class geneOrthologs(Resource):
    @cache.cached(query_string=True)
    def get(self, tax_id, accession):
        data = Gene(accession).getOrthologs()
        result = []
        for i in data:
            result.append({'name': i["ortholog"]['name']}) #'function': i["ortholog"]['function']
        export = {"data": result}
        return export


api.add_resource(geneOrthologs, '/gene/<string:tax_id>/<string:accession>/orthologs')


@api.route('/network/<int:tax_id>/<string:accession>')
class get_neighbors(Resource):
    @cache.cached(query_string=True)
    def get(self, tax_id, accession):
        """Network around a transcript. Query args: k (neighbours, default 30), hops (1 or 2)."""
        k = request.args.get('k', 30, type=int)
        hops = request.args.get('hops', 1, type=int)
        return Gene(accession).findManyNeighbors(tax_id, k=k, hops=hops)


api.add_resource(get_neighbors, '/network/<string:tax_id>/<string:accession>')


@api.route('/<string:accession>/ontology')
class geneGetOntology(Resource):
    @cache.cached(query_string=True)
    def get(self, accession):
        data = Gene(accession).getGO()
        export = [dict(i["ontology"], evidence=i["evidence"]) for i in data]
        data = {"data": export}
        return data


api.add_resource(geneGetOntology, '/<string:accession>/ontology')


class querySpecies(Resource):
    def get(self, tax_id, query):
        result2 = Species().query(tax_id, query.lower())
        export = {"data": result2}
        return export


api.add_resource(querySpecies, '/<string:tax_id>/<string:query>', methods=["GET"])


class get_sra(Resource):
    def get(self, tax_id):

        result = Species().list_sra(tax_id)
        export = {"data": result}
        return export


api.add_resource(get_sra, '/<string:tax_id>/get_sra', methods=["GET"])


@api.route('/fulltext/<string:tax_id>/<string:query>')
class getFulltext(Resource):
    def get(self, tax_id, query):
        data = Species().query(tax_id, query)
        data = {"data": data}
        return data


@api.route('/<string:accession>/publications/')
class getGenePublications(Resource):
    @cache.cached(query_string=True)
    def get(self, accession):
        data = Gene(accession).getPublications()
        export = []
        for i in data:
            i = i["citing_this"]
            export.append({"doi": i[0], "year": i[1], "title": i[2], "citing": i[3]})
        return {"data": export}

        # return {'task': 'Say "Hello, World!3"'}
api.add_resource(getGenePublications, '/gene/<string:accession>/publications')


class getSingleGene(Resource):
    @cache.cached(query_string=True)
    def get(self, tax_id, accession):
        data = Gene(accession).getOneGene()
        return data


api.add_resource(getSingleGene, '/species/<string:tax_id>/<string:accession>')


@api.route('/gene/<string:tax_id>/<string:accession>/gff')
class geneGetGFF(Resource):
    @cache.cached(query_string=True)
    def get(self, tax_id, accession):

        import pysam
        url = Species().get_file(tax_id, 'gff')
        gene = Gene(accession).getOneGene()

        tbx = pysam.TabixFile(url)

        gff_out = []
        export = []
        for i in gff_out:
            export.append({"start": i.start, "stop": i.end, "transcript": i.attributes, "locus": i.sequence,
                           "feature": i.feature, "strand": i.strand, "score": i.score, "frame": i.frame})
        export = {"data": export}
        return export


api.add_resource(geneGetGFF, '/gene/<string:tax_id>/<string:accession>/gff')


class geneGetPathway(Resource):
    @cache.cached(query_string=True)
    def get(self, id, gid):

        data = Gene_n(gid).getReactions()

        data = [p for p in data]

        result = {}
        result["RX"] = []
        result["PW"] = []

        for i in data:
            result["RX"].append(i[0])
            try:
                result["PW"].append(i[1][0][1])
            except:
                result["PW"].append('No information on pathway')

        return result


api.add_resource(geneGetPathway, '/gene/<string:id>/<string:gid>/reaction')
###


class getSamples(Resource):
    def get(self, tax_id):
        data = Species().sra_meta(tax_id)

        result = [{"tax_id": p[0], "sample_description":p[1], "experiment_alias":p[2], "experiment_title":p[3], "experiment_accession":p[4], "tissue":p[5], "sample_accession":p[6], "dev_stage":p[7], "study_title":p[8],
                   "sample_alias":p[9], "study_alias":p[10], "sample_title":p[11], "study_accession":p[12], "attributes":p[13]} for p in data]

        # expInfo = expressioninfo.query.filter_by(
        #    species=tax_id).all()  # return(t)
        # for p in expInfo:

        result = {"data": result}
        return result


api.add_resource(getSamples, '/<string:tax_id>/samples')


###
class geneDomains(Resource):
    @cache.cached(query_string=True)
    def get(self, accession, tax_id):
        data = Gene(accession).getDomains(tax_id)
        data = {"data": data}#[{"type": p[0], "name":p[1], "evalue":p[2],"start":p[3], "stop":p[4]} for p in data]}
        return data


api.add_resource(geneDomains, '/gene/domain/<string:tax_id>/<string:accession>')

##


class domain(Resource):
    @cache.cached(query_string=True)
    def get(self, id):
        data2 = Domain(id).findDomain()
        data = []
        for p in data2:
            data.append(
                {"accession": p[0], "taxId": p[1], "species": p[2], "name": p[3]})

        return data


api.add_resource(domain, '/domain/<string:id>/')


###

class create_list(Resource):
    def get(self, list_name):
        import random
        import string

        letters = string.ascii_lowercase
        string_id = ''.join(random.choice(letters) for i in range(8))
        data = genelist(string_id).create(list_name)
        return data


api.add_resource(create_list, '/list/create/<string:list_name>/')


class add_to_list(Resource):
    def post(self):
        data = request.get_json()
        tax_id = request.form.get('tax_id')
        list_name = "Favorites"
        gene_list = request.form.get("gene")
        user_email = request.form.get("user_email")
        genelist(user_email).add_to(list_name, tax_id, [gene_list])
        return


api.add_resource(add_to_list, '/list/add_to_list')


class remove_from_list(Resource):
    def post(self):
        log.debug("ok")
        data = request.get_json()
        tax_id = request.form.get('tax_id')
        list_name = "Favorites"
        gene = request.form.get("gene")
        user_email = request.form.get("user_email")
        log.debug("%s", user_email)
        genelist(user_email).delete_from(list_name, tax_id, gene)
        return "removed"+user_email+" "+gene+" "+tax_id+" "+list_name


api.add_resource(remove_from_list, '/list/remove_from_list')


class view_list(Resource):
    def get(self, list_id):
        if current_user.is_authenticated:
            data = genelist(current_user.email).view(list_id)

            return data
        else:
            return "api.abort(404)"


api.add_resource(view_list, '/list/view/<string:list_id>/')


# LISTS END

@api.route('/ortholog/<string:id>')
class ortholog(Resource):
    @cache.cached(query_string=True)
    def get(self, id):
        data2 = Ortholog(id).findOrthologs()
        data = []
        for p in data2:
            # , "evidence":[p[4]]})
            data.append(
                {"accession": p[0], "taxId": p[1], "species": p[2], "name": p[3]})

        return data


api.add_resource(ortholog, '/ortholog/<string:id>')


def _datatables_args():
    """Server-side DataTables parameters, with the page size capped at 500."""
    args = request.args
    return (args.get("draw", 0, type=int), args.get("start", 0, type=int),
            min(max(args.get("length", 500, type=int), 1), 500), args.get("search[value]", "", type=str))


@api.route('/ortholog/<string:id>/members')
class orthologMembers(Resource):
    def get(self, id):
        draw, start, length, search = _datatables_args()
        total, filtered, rows = Ortholog(id).members(start, length, search)
        return {"draw": draw, "recordsTotal": total, "recordsFiltered": filtered, "data": rows}


@api.route('/ortholog/<string:id>/species')
class orthologSpecies(Resource):
    def get(self, id):
        return Ortholog(id).species_counts()


@api.route('/ortholog/<string:id>/neighbors')
class orthologNeighbors(Resource):
    def get(self, id):
        draw, start, length, search = _datatables_args()
        total, filtered, rows = Ortholog(id).neighbors_page(start, length, search)
        return {"draw": draw, "recordsTotal": total, "recordsFiltered": filtered, "data": rows}


class goEnrichment(Resource):
    def get(self, geneList):
        """GO enrichment (hypergeometric p, BH q) for a comma separated list; ?tax_id= optional."""
        genelist = [g for g in geneList.split(",") if g]
        tax_id = request.args.get('tax_id') or bulk(genelist).infer_tax_id()
        return go_enrichment_rows(genelist, tax_id)


api.add_resource(goEnrichment, '/goEnrichment/<string:geneList>')

# {% for g in go %}
# <tr>
#  <td>{{ g['namespace'] }}</td>
#  <td><a href="{{url_for('data_app.ontology', term=g['name'])}}">{{ g["function"] }}</a></td>
#  <td><a href="{{url_for('data_app.ontology', term=g['name'])}}">{{ g["name"] }}</a></td>
#  <td>{{ g['ontology_counts'] }} / {{ g['total_counts'] }}</td>
#  <td>{{ g['pvalue'] }} </td>


class bulk_genes(Resource):
    def get(self, tax_id, genelist):
        genelist = genelist.split(",")
        result = api_query(genelist).query_genelist(genelist)
        return Response(json.dumps(result), mimetype='application/json')


api.add_resource(bulk_genes, '/ql/<string:tax_id><string:genelist>')


class coexpressionList(Resource):
    def get(self, accession):
        data = Gene(accession).findNeighbors()
        data = [p for p in data]
        export = []
        for i in data:
            x = {"accession": i["name"], "description": i["function"], "ortholog": i["ortholog"],
                 "species": i["species"], "type": i["edge_type"], "method": i["edge_method"],
                 "confidence": i["value"]}
            export.append(x)

        export = {"data": export}
        return export


api.add_resource(coexpressionList, '/coexpressionList/<string:accession>')


@api.route('/search')
@api.param('id', 'The cat identifier')
@api.response(404, 'Cat not found')
class search(Resource):
    @cache.cached(query_string=True)
    def get(self):
        return "data"


#
api.add_resource(search, '/search/<string:gid>/<string:id>')


class getExpression(Resource):
    def get(self, tax_id, accession_list):
        accession_list = accession_list.split(",")
        accession_list = [p.upper() for p in accession_list]

        if len(accession_list) > 1:
            accession_list = tuple([str(p) for p in accession_list])
        else:
            accession_list = "('"+"','".join(accession_list)+"')"

        info = Expression.experiments(tax_id)

        df = Expression.accession(tax_id, accession_list)
        if df.shape[0]==0:
            return Response("No data")

        merged = pd.merge(df, info, on="sample")

        grouped = merged.groupby(["accession", "sampleDescription"], as_index=False)
        grouped = grouped["exp"].agg([np.mean, np.std]).reset_index()
        return Response(grouped.to_json(), mimetype="application/json")

api.add_resource(getExpression, '/exp/<tax_id>/<accession_list>')
