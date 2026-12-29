#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Sun Apr  5 10:46:57 2020

@author: oesthans
"""

import rdflib
from collections import defaultdict

g = rdflib.Graph()
g.load('https://biocyc.org/META/pathway-biopax?type=3&object=PWY-7730')
# pathway830
pathways = {}


# x = g.predicate_objects(subject="http://http://BioCyc.org//META/pathway-biopax?type=3%38object=PWY-7730#BiochemicalPathwayStep1117")
#[p for p in x]

for s, p, o in g:
    if "biochemicalpathway" in s.lower():
        print(s)
        x = g.predicate_objects(s)
        for j in x:
            print(j[0].split("#"))
            print(j[1].split("#"))

            break

pathways2 = defaultdict(list)
for s, p, o in g:
    if "#" in o:
        o = o.split("#")[1]
    if "#" in p:
        p = p.split("#")[1]
    if "#" in s:
        s = s.split("#")[1]
    pathways2[str(s).lower()].append([str(p).lower(), str(o).lower()])

    if s not in pathways:
        pathways[str(s).lower()] = defaultdict(list)
        pathways[str(s).lower()][str(p).lower()].append(str(o).lower())

    else:
        pathways[str(s).lower()][str(p).lower()].append(str(o).lower())


for i in pathways:
    if "biochemicalpathway" in i:
        print(str(i))
        print(pathways[i])

    if "biochemicalreaction" in i:
        # print(i)
        # print(pathways[i])

        #ec = pathways[i]["ECNUMBER"][0]
        #stdName = pathways[i]["STANDARDNAME"][0]
        #print(stdName, ec)
        for j in pathways[i]["RIGHT"]:
            if "SMALLMOLECULE" in j:
                print(pathways[j])

        for j in pathways[i]["RIGHT"]:
            if "SMALLMOLECULE" in j:
                print(pathways[j])

        "unificationref"
        if db == "metacyc

#[pathways[p] for p in pathways["SmallMoleculeReference565"]["xref"]]

list(set(pathways.keys()))


# biosource661
# pathways["BiochemicalPathwayStep703"]


for i in pathways:
    if "pathwaystep" in i:
        print(i)
        print(pathways[i])


# pathways["pathway830"]
