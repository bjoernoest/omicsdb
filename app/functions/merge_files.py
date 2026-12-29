#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Sun Sep 29 08:50:02 2019

@author: oesthans
"""

from neo4j import GraphDatabase
import numpy as np
import os
import glob
import pandas as pd

from app.models import Files


@celery.task(bind=True)
def task_upload_annotation(self, tax_id, path):
    df = pd.read_csv(path+".gz", sep='\t', header=0)
    Species().upload_annotation(tax_id, df)

# @celery.task(bind = True)
@data_app.route('/tool/e2p2/<int:tax_id>')
def run_e2p2(tax_id):

    task_run_e2p2(tax_id)


@celery.task(bind=True)
def task_run_e2p2(self, tax_id):
    data_upload(tax_id).e2p2()
    #df = pd.read_csv(path+".gz", sep = '\t', header = 0)
    #Species().upload_annotation(tax_id, df)
    return '[]'


driver = GraphDatabase.driver(os.environ.get('NEO4J_URI', 'bolt://localhost:7687'), auth=(os.environ.get('NEO4J_USER', 'neo4j'), os.environ.get('NEO4J_PASSWORD', 'neo4j')))


def get_db():
    neo4j_db = driver.session()
    return neo4j_db


def plot_degree(edgelist):
    # https://networkx.github.io/documentation/stable/auto_examples/drawing/plot_degree_histogram.html

    degree_sequence = sorted([d for n, d in G.degree()], reverse=True)  # degree sequence
    # print "Degree sequence", degree_sequence
    degreeCount = Counter(degree_sequence)
    deg, cnt = zip(*degreeCount.items())
    fig, ax = plt.subplots()
    plt.scatter(deg, cnt, color='b')

    plt.title("Degree Histogram")
    plt.ylabel("Log(Count)")
    plt.xlabel("Log(Degree)")
    plt.xscale("Log")
    plt.yscale("Log")

    # draw graph in inset
    plt.axes([0.4, 0.4, 0.5, 0.5])
    plt.axis('off')
    plt.savefig("test.png")
    plt.show()
    return plt

    # "analyse network
    def statistics(G):
        nx.all_simple_paths(G, source, target, cutoff=None)[source]
        nx.all_pairs_shortest_path(G, cutoff=None)
        nx.density(G)
        nx.number_of_edges(G)
        nx.nodes_with_selfloops(G)
        nx.number_of_nodes(G)
        # Structrural holes
        # Degree
        # coreness
        # k/step markov
        # subgraph centrality
        # within module zscore
        # katz status
        # closeness
        # proximity prestige
        # eigenvector centrality
        # betweenness bary center score
        # clustering coefficient
        # load_centrality

        # degree_centrality(G)
        # closeness_centrality(G[, u, distance, …])
        # edge_betweenness_centrality


def task_generate_network(self, *arg):

    import networkx as nx
    df = read_csv(file, sep='\t')
    df = df.corr()
    df = df[df > 0.9]


def upload_network(edgelist, tax_id, rel_type, method):

    edgelists = chunks(edgelist, 30000)
    for lists in edgelists:
        db = get_db()
        db.run("""UNWIND $batch as row
                MATCH (a:gene {species: $tax_id, transcriptName: row[0]})
                MATCH (b:gene {species: $tax_id, transcriptName: row[1]})
                MERGE (a)-[:relationship {rel_type: $rel_type, method: $method, value: row[2] }]-(b)""", edgelist=edgelist, rel_type=rel_type, method=method, tax_id=tax_id)
        db.close()


exp_file = "/home/oesthans/Documents/Phytozome/Species/araCDSSalmonCount.txt"
