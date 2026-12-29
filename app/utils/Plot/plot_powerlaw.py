import os
# -*- coding: utf-8 -*-
"""
Spyder Editor

This is a temporary script file.
"""

from neo4j import GraphDatabase
from matplotlib import pyplot

import numpy as np
from collections import Counter, defaultdict
import matplotlib.pyplot as plt
folder = ""

driver = GraphDatabase.driver(os.environ.get('NEO4J_URI', 'bolt://localhost:7687'), auth=(os.environ.get('NEO4J_USER', 'neo4j'), os.environ.get('NEO4J_PASSWORD', 'neo4j')))


def neo4j_getDegree(tax_id):
    db4j = driver.session()
    data = db4j.run("""MATCH (g:gene {species:5518})-[r]-(:gene)
        RETURN count(r) as count, g.name as g
        """)
    db4j.close()
    dicto = defaultdict(list)

    for i in data:
        dicto[i["count"]].append(i["g"])

    for i in dicto:
        dicto[i] = len(dicto[i])

    return dicto


data = neo4j_getDegree(5518)

x2 = data.keys()
y2 = data.values()

fig = plt.figure()
ax1 = fig.add_subplot(111)

pyplot.subplot(1, 1, 1)
pyplot.scatter(x2, y2, s=20, c='g', marker="o", alpha=0.5)

#pyplot.scatter(x2, y2, s=20, c='b', marker="o", alpha=0.5,label='Selmo - Phytozome v. 10')

pyplot.yscale('log')
pyplot.xscale('log')

pyplot.xlabel('Degree')
pyplot.ylabel('Genes')
pyplot.legend(loc=2, prop={'size': 6})
pyplot.legend(loc='upper right')

# pyplot.show()


def powerlaw_plot(edgelist):
    # edgelist="C:/Users/oesthansen/Documents/Bioinformatics/magnaporthe/Kallisto/condition_treated_results2.hrr_pearson_edgelist"

        # print("test")
    edgelist = open(edgelist, "r").readlines()
    numEdge = defaultdict(int)

    edgeDic = defaultdict(list)

    for edge in edgelist:
        edge = edge.strip().split("\t")
        edgeDic[edge[0]].append(edge[1])
        edgeDic[edge[1]].append(edge[0])

    for edge in edgeDic:
        numEdge[len(edgeDic[edge])] += 1

    x1, y1 = [], []
    x2, y2 = [], []
    for u in numEdge:
        x2.append(np.log10(int(u)))
        y2.append(np.log10(int(numEdge[u])))
        x1.append((int(u)))
        y1.append((int(numEdge[u])))

    fig = plt.figure()
    ax1 = fig.add_subplot(111)
    # ax1.set_ylim([])
    # ax1.set_xlim([0.5,3.5])

    #a = [ pow(10,i) for i in range(10) ]

    pyplot.subplot(1, 1, 1)
    pyplot.scatter(x2, y2, s=20, c='g', marker="o", alpha=0.5)

    #pyplot.scatter(x2, y2, s=20, c='b', marker="o", alpha=0.5,label='Selmo - Phytozome v. 10')

    pyplot.yscale('log')
    pyplot.xscale('log')

    pyplot.xlabel('Degree')
    pyplot.ylabel('Genes')

    pyplot.legend(loc=2, prop={'size': 6})
    pyplot.legend(loc='upper right')

    # pyplot.show()
    pyplot.savefig("Powerlaw.pdf", dpi=300, format="pdf")


powerlaw_plot(
    "C:/Users/oesthansen/Documents/Bioinformatics/magnaporthe/Kallisto/condition_treated_results2.hrr_pearson_edgelist")
