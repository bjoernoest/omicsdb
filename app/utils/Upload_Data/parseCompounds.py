#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Tue Mar 31 19:53:56 2020

@author: oesthans
"""

import glob
import pandas as pd


directory = "/home/oesthans/Downloads/pathways/"

files = glob.glob(directory+"compounds/*")


compounds = []
reactions = []
for file in files:
    df = pd.read_csv(file, sep="\t")
    for row in df.iterrows():
        row = row[1]
        compounds.append((row["Compound_id"], row["Compound_common_name"],
                          row["Molecular_weight"], row["Chemical_formula"], row["Smiles"], row["Links"]))
        #reactions.append((row["EC"], row["Compound_id"]))
        try:
            reaction = row["Reaction_equation"]
            if "<-->" in reaction:
                x = reaction.split("<-->")
                for j in x[0].split("+"):
                    reactions.append((row["EC"], j.strip()))
                    reactions.append((j.strip(), row["EC"]))

            elif "<" in reaction:

                x = reaction.split("<-")
                for j in x[0].split("+"):
                    reactions.append((row["EC"], j.strip()))

            elif ">" in reaction:
                x = reaction.split("->")
                for j in x[0].split("+"):
                    reactions.append((j.strip(), row["EC"]))
        except:
            print(file, row)

print(len(reactions))

reactions = list(set(reactions))
reaction2 = ["\t".join(p) for p in reactions]
print(len(reactions))

v = open(directory + "reactions.tsv", "w")
v.write("\n".join(reaction2))
v.close()

plots = []
#compounds= list(set(compounds))
#import subprocess
# for compound in compounds:
#    if str(compound[4])!='nan':
#        plots.append(["obabel", '-:"'+compound[4]+'"', "-O","compounds/"+compound[0]+".svg"])
#subprocess.call(["obabel", "-:"+compound[4], "-O","compounds/"+row[0]])

#plots= [" ".join(map(str,p)) for p in plots]
#plots = list(set(plots))

#v = open("plots.sh","w")
# v.write("\n".join(plots))
# v.close()


compounds2 = ["\t".join(map(str, p)) for p in compounds]
print(len(compounds))

v = open(directory + "compounds.tsv", "w")
v.write("\n".join(compounds2))
v.close()
