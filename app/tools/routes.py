#!/usr/bin/env python3.7
# -*- coding: utf-8 -*-
"""
Created on Sun Sep 29 08:50:02 2019

@author: oesthans
"""
from flask import request, render_template, jsonify, Response, current_app
from app.models import Files, bulk, Expression, Gene, Ontology

from app.utils import generate_network
from app.utils.go_enrichment import go_enrichment_rows
from app.tools import tools_app
from app import basedir, db

import pandas as pd
import numpy as np
import urllib.request, json
import requests
import scipy
import matplotlib.pyplot as plt
import seaborn as sns
import io
import mpld3
import base64
import os
import re
import glob
import logging
import subprocess
# experimental
from clustergrammer import Network

log = logging.getLogger(__name__)


def result_list_to_dict(result_list):
    # for x in result_list:
    x = result_list[1:]
    # return result_list
    return{'id':  x[2], 'name': x[0], 'evalue':  result_list[10], "PercentID":  result_list[2]}
    # return {name:   result_list[index] for index, name in info_dict.items()}


def format_blast_output(raw_output):
    """Given raw blast output, convert to a list of lists, each sublist
    containing the output from one line."""
    output_lines = raw_output.split('\n')
    output_as_lists = [line.split() for line in output_lines if len(line)]
    return [result_list_to_dict(l) for l in output_as_lists]


@tools_app.route('/advanced_search', methods=['GET', 'POST'])
def advanced_search():
    return render_template("tools/advanced_search.html")


BLAST_ROOT = os.environ.get('BLAST_DB_DIR', os.path.join(basedir, 'static', 'BLAST'))


@tools_app.route('/blast', methods=['GET', 'POST'])
@tools_app.route('/blast/<tax_id>', methods=['GET', 'POST'])
def blast(tax_id=None):
    if request.method == 'POST':
        sequence = "".join((request.values.get("sequence") or "").split())
        tax_id = tax_id or request.values.get("tax_id")
        try:
            evalue = str(float(request.values.get("evalue") or 0.005))
        except ValueError:
            return jsonify({"error": "evalue must be a number"}), 400
        if not sequence or not re.fullmatch(r"[A-Za-z*\-]+", sequence):
            return jsonify({"error": "Enter a protein sequence (letters only)"}), 400
        if not tax_id or not re.fullmatch(r"\d+", str(tax_id)):
            return jsonify({"error": "Select a species"}), 400

        db_path = os.path.join(BLAST_ROOT, str(tax_id))
        if not glob.glob(db_path + ".p*"):
            return jsonify({"error": "No BLAST database for this species"}), 404

        # Argument list + stdin: the sequence never reaches a shell.
        try:
            proc = subprocess.run(
                ['blastp', '-db', db_path, '-evalue', evalue, '-outfmt', '6'],
                input=sequence.encode(), capture_output=True, timeout=120)
        except FileNotFoundError:
            return jsonify({"error": "blastp is not installed on the server"}), 503
        except subprocess.TimeoutExpired:
            return jsonify({"error": "BLAST timed out"}), 504
        if proc.returncode != 0:
            log.warning("blastp failed: %s", proc.stderr.decode(errors="replace")[:500])
            return jsonify({"error": "BLAST failed"}), 500
        return jsonify(format_blast_output(proc.stdout.decode()))

    files = Files.get_files("blastDB")
    return render_template("tools/blast3.html", title="BLAST", meta="Find proteins using BLAST", template=True, files=files)


@tools_app.route('/get_expression_values/<int:tax_id>/<accessions>')
def get_expression_values(tax_id, accessions):
    accessions = accessions.split(",")
    if len(accessions) > 1:
        accessions = tuple([str(p) for p in accessions])
    else:
        accessions = "('"+accessions[0]+"')"
    log.debug("%s accessions: %s", len(accessions), accessions)

    info = Expression.experiments(tax_id)
    df = Expression.accession(tax_id, accessions)

    long = df.join(info.set_index('sample'), on='sample')

    df = long.groupby(["accession", "sampleDescription"], as_index=False)["exp"].agg(
        ['mean', 'std'])
    df = df.reset_index()
    #df = np.log2(df)
    df = df.fillna(0)
    # print(df.shape)
    #df = df[(df.sum(axis=1) != 0)]
    # print(df.shape)
    data = df.to_csv(index=False)
    #data = data.to_dict(orient = 'records')
    #data = {"data":data}
    return Response(data, mimetype="text/plain")


@tools_app.route('/plot', methods=["GET", "POST"])
def bulk_plot():
    tax_id = request.args.get("tax_id")
    genes = request.args.get("genes")
    if tax_id is None and genes is None:
        return render_template('tools/bulk_search.html', type="tools_app.bulk_plot", title="Compare expression profiles")
    else:
        genes = [p["value"] for p in json.loads(genes)]

        url = request.url_root+"api/exp/"+tax_id+"/"+",".join(genes)
        s = requests.get(url).content
        df = pd.read_json(io.StringIO(s.decode('utf-8')))
        plt.figure(figsize=(20, 50))
        df = df.pivot(index='accession', columns='sampleDescription', values='mean').T

        chart = df.plot()

        chart.set_xticklabels(df.index, rotation=90)

        chart.legend(loc='center left', bbox_to_anchor=(1.0, 0.5))
        figfile = io.BytesIO()
        plt.savefig(figfile, format='svg', bbox_inches='tight')
        figfile.seek(0)  # rewind to beginning of file
        plot = base64.b64encode(figfile.getvalue()).decode("utf-8")

    return render_template('tools/bulk_plot.html', genes=genes, tax_id=tax_id, plot=plot)


@tools_app.route('/inchlib', methods=["GET", "POST"])
def inclib():
    return render_template("tools/inchlib.html")


@tools_app.route('/clustergrammer', methods=["GET", "POST"])
def clustergrammer():
    # make network object and load DataFrame, df
    #net = Network()
    # net.load_df(df)
    # Z-score normalize the rows
    #net.normalize(axis='row', norm_type='zscore', keep_orig=True)

    # filter for the top 100 columns based on their absolute value sum
    #net.filter_N_top('col', 100, 'sum')

    # cluster using default parameters
    # net.cluster()

    # save visualization JSON to file for use by front end
    #net.write_json_to_file('viz', 'mult_view.json')
    return render_template("tools/clustergrammer.html")


@tools_app.route('/heatmap', methods=["GET", "POST"])
def bulk_heatmap():
    tax_id = request.args.get("tax_id")
    genes = request.args.get("genes")
    if tax_id is None and genes is None:
        return render_template('tools/bulk_search.html', type="tools_app.bulk_heatmap", title="Create heatmap of expression profiles")
    else:
        genes = [p["value"] for p in json.loads(genes)]

        url = request.url_root+"api/exp/"+tax_id+"/"+",".join(genes)
        s = requests.get(url).content
        df = pd.read_json(io.StringIO(s.decode('utf-8')))
        plt.figure(figsize=(80, 100))

        #info = Expression.experiments(tax_id)
        #df = Expression.accession(tax_id, genes)

        #long= df.join(info.set_index('sample'), on='sample')

        # df = long.groupby(["accession", "sampleDescription"],as_index=False)["exp"].agg(
        #                          ['mean'])
        df = df.reset_index()
        df = df.pivot(index='accession', columns='sampleDescription', values='mean').T
        df.index = [p[0:30] for p in df.index]
        #data = data.to_dict(orient = 'records')
        #data = {"data":data}

        #import matplotlib.pyplot as plt
        #fig, ax = plt.subplots()self.fail('message')

        # for key, group in df.groupby('accession'):
        #    group.plot('sampleDescription', 'mean', yerr='std',
        #               label=key, ax=ax)

        # plt.show()

        chart = sns.clustermap(df, cmap="YlGnBu")

        figfile = io.BytesIO()
        #plt.savefig(figfile, format='pdf')
        plt.tight_layout()
        plt.savefig(figfile, format='png', dpi=300)
        figfile.seek(0)  # rewind to beginning of file
        figdata_png = base64.b64encode(figfile.read())
        plot = base64.b64encode(figfile.getvalue()).decode("utf-8")
        # df.plot(ax=ax)

        #fig.savefig(io, format='png')
        #plot = base64.encodestring(io.getvalue())
        # return base64.decodestring(plot)
        return render_template('tools/bulk_plot.html', genes=genes, tax_id=tax_id, plot=plot)


@tools_app.route('/get_expressioninfo/<int:tax_id>')
@tools_app.route('/get_expressioninfo/<int:tax_id>/<group>')
def get_expressioninfo(tax_id, group = None):
    if group==None:
        data = Expression.experiments(tax_id)
        #data = data.to_json(orient = 'index')
        data = data.to_dict(orient='records')
        data = {"data": data}
        return json.dumps(data)
    else:
        data = Expression.experiments(tax_id)
        data = list(data.groupby(group).groups.keys())
        data = [{"group":p, "query":p.replace(" ", "_")} for p in data]
        #data = data.to_json(orient = 'index')
        #data = data.to_dict(orient='records')
        data = {"data": data}
        return json.dumps(data)


@tools_app.route('/view_expressioninfo')
@tools_app.route('/view_expressioninfo/<tax_id>')
def view_expressioninfo(tax_id=None, group = None):

    return render_template('expression/view_info.html', tax_id=tax_id, group = group)


@tools_app.route('/get_expressiondata/<tax_id>/<sample>')
@tools_app.route('/get_expressiondata/<group>/<tax_id>/<sample>')
def get_expression(tax_id, sample, group = None):
    if group==None:
        samples = tuple([str(p) for p in sample.split(",")])
        #samples = ("FG3_DN_2_1_fusarium.CEL","FG3_DN_2_2_fusarium.CEL","FG3_DN_4_2_fusarium-1.CEL")
        data = Expression.expression_values(samples, tax_id)
        #data = data.to_json(orient = 'table')

        data = data.pivot(index='accession', columns='sample', values='exp')
        df = data[(data.sum(axis=1) != 0)]

        data["class"] = np.zeros(len(data.index))
        data["accession"] = data.index
        log.debug("%s", data.head())
        data.columns = ["feature1", "feature2", "feature3", "class", "accession"]
        data = data.to_csv(index=False)
        return Response(data, mimetype="text/plain")
    else:
        experiments = Expression.experiments(tax_id)
        samples = sample.replace("_", " ").split(",")
        #print(samples)
        sample = experiments[experiments[group].isin(samples)]

        samples = tuple([str(p) for p in sample["sample"].values])

        #print(samples.loc["sample"])
        data = Expression.expression_values(samples, tax_id)

        data = pd.merge(sample, data)
        data = data.groupby([group,"accession"]).mean().reset_index()
        data.pop("species")
        data = data.to_csv(index = False)
        return Response(data, mimetype="text/plain")

        #data.pop("species")
        #print(data)
        #return data.to_json()
        #data = Expression.expression_values(samples, tax_id)


@tools_app.route('/view_expressiondata/<int:tax_id>')
@tools_app.route('/view_expressiondata/<int:tax_id>/<group>')
def view_expressiondata(tax_id, group =None, methods=['POST', 'GET']):
    samples = request.args.getlist('samples')
    return render_template('expression/view_data.html', tax_id=tax_id, samples=samples, group = group)


@tools_app.route('/network', methods=["GET", "POST"])
def bulk_network():
    tax_id = request.args.get("tax_id")
    genes = request.args.get("genes")

    if tax_id is None and genes is None:
        # type defines where action form submit
        return render_template('tools/bulk_search.html', type="tools_app.bulk_network", title="Get network")

    genelist = parse_genes(genes)
    k = request.args.get('k', 10, type=int)
    network = bulk(genelist, tax_id).getNetwork(k=k)
    genes_found = sorted((n["data"] for n in network["nodes"]),
                         key=lambda d: (not d["query"], d["name"]))
    return render_template('tools/bulk_network.html', network=json.dumps(network),
                           genes=genes_found, query=genelist, tax_id=tax_id)


def parse_genes(genes):
    """Gene ids from the Tagify JSON ([{"value": ...}]) or a comma/whitespace separated list."""
    if not genes:
        return []
    try:
        values = [str(p["value"]) for p in json.loads(genes)]
    except (ValueError, TypeError, KeyError):
        values = [genes]
    # a single tag may itself hold several ids ("AT1G09970.1,AT5G11650.2")
    ids = [v for value in values for v in re.split(r"[\s,;]+", value) if v]
    return list(dict.fromkeys(ids))[:500]


@tools_app.route('/genelist2')
def get_genelist():
    tax_id = request.args.get("tax_id")
    genelist = request.args.getlist('genes')
    go = go_enrichment_rows(genelist, tax_id)
    return render_template("tools/bulk_genelist.html", q=",".join(genelist), genelist=genelist,
                           go=go, species=tax_id)


@tools_app.route('/enrichment/go', methods=['GET', 'POST'])
def go_enrichment():
    tax_id = request.args.get("tax_id")
    genes = request.args.get("genes")
    if tax_id is None and genes is None:
        return render_template('tools/bulk_search.html', type="tools_app.go_enrichment", title="GO enrichment", description = "Identify enriched GO terms in a list of genes")
    genes = parse_genes(genes)
    go = []
    for gene in genes:
        go += [p["ontology"]["name"] for p in Gene(gene).getGO(tax_id)]
    go = sorted(set(go))

    ontologies = Ontology(go).getAncestors()
    # Colour terms by their BH-adjusted enrichment q-value
    enrichment = {row["name"]: row["qvalue"] for row in go_enrichment_rows(genes, tax_id)}
    ontologies = generate_network.generateNetwork(ontologies, go, pvalues=enrichment)
    return render_template("tools/go_enrichment.html", genes=",".join(genes), tax_id=tax_id,
                           network=json.dumps(ontologies),
                           description="Identify enriched GO terms in a list of genes")


@tools_app.route('/api/enrichment/go/<tax_id>/<genelist>', methods=['GET', 'POST'])
def ap2i_go_enrichment(genelist=None, tax_id=None):
    return jsonify({"data": go_enrichment_rows(genelist.split(","), tax_id)})


@tools_app.route('/api/dump/go/<tax_id>/<genelist>')
def dump_go_list(genelist=None, tax_id=None):
    cols = ["namespace", "ontology_counts", "total_counts", "name", "function", "pvalue", "qvalue"]
    lines = ["\t".join(cols)]
    for row in go_enrichment_rows(genelist.split(","), tax_id):
        lines.append("\t".join(str(row[c]) for c in cols))
    return Response("\n".join(lines) + "\n", mimetype="text/tab-separated-values",
                    headers={"Content-Disposition": "attachment; filename=go_enrichment.tsv"})


@tools_app.route('/api/dump/gene/<tax_id>/<genelist>', methods=['GET', 'POST'])
def dump_gene_list(genelist=None, tax_id=None):
    if request.method == 'GET':
        temp = []
        export = []
        genelist = genelist.split(",")
        for gene in genelist:
            x = Gene(gene).getGO(str(tax_id))
            for i in x:
                export.append({"gene": gene, "namespace": i["ontology"]["namespace"], "name": i["ontology"]
                               ["name"], "function": i["ontology"]["function"], "evidence": i["evidence"]})
            #    export.append(gene,+"\t"+"\t".join(map(str, i[0].values()))+"\t"+i[1])
        export = json.dumps({"data": export})
        return Response(export, mimetype="application/json")


@tools_app.route('/')
def tools():
    return render_template("tools/tools.html")
