#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Thu Apr  2 10:58:43 2020

@author: oesthans
"""

#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Tue Mar 31 19:53:56 2020

@author: oesthans
"""


import glob
import pandas as pd
directory = "/home/oesthans/Downloads/pathways/"
files = glob.glob(directory+"pathways/*")

pathways = []
pathway_reactions = []
compounds = []
reactions = []
annotation_reaction = []
for file in files:
    df = pd.read_csv(file, sep="\t")
    for row in df.iterrows():
        row = row[1]

        pathways.append([row['Pathway-id'], row['Pathway-name']])
        reactions.append([row['Reaction-id'], row['EC']])
        pathway_reactions.append([row['Pathway-id'], row['Reaction-id']])

        annotation_reaction.append([row["Reaction-id"], row["Protein-id"].split("-")[0]])
        annotation_reaction.append([row["Reaction-id"], row["Gene-id"].split("-")[0]])
        annotation_reaction.append([row["Reaction-id"], row["Gene-name"].split("-")[0]])


v = open(directory+"pathways.tsv", "w")
v.write("\n".join(set(['\t'.join(p) for p in pathways])))
v.close()

v = open(directory+"reactions.tsv", "w")
v.write("\n".join(set(['\t'.join(p) for p in reactions])))
v.close()


v = open(directory+"pathway_reactions.tsv", "w")
v.write("\n".join(set(['\t'.join(p) for p in pathway_reactions])))
v.close()


v = open(directory+"gene_reactions.tsv", "w")
v.write("\n".join(set(['\t'.join(p) for p in annotation_reaction])))
v.close()
