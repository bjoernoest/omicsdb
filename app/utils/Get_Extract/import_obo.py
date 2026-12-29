import os
# -*- coding: utf-8 -*-
"""
Created on Mon Apr 04 20:01:40 2016

@author: bhansen
"""

from neo4j import GraphDatabase

driver = GraphDatabase.driver(os.environ.get('NEO4J_URI', 'bolt://localhost:7687'), auth=(os.environ.get('NEO4J_USER', 'neo4j'), os.environ.get('NEO4J_PASSWORD', 'neo4j')))


def get_db():
    neo4j_db = driver.session()
    return neo4j_db


num = 0
dataType = ""
save = ""
goDic = {}
count = 0
a = open("Obo/go-basic.obo", "r").readlines()
for i in range(len(a)):
    if "[Term]" in a[i]:
        num = 0
        count += 1
        print(count)
        go1 = a[i+1].split()[1].rstrip()
        namespace = a[i+2].split(": ")[1].rstrip()
        name = a[i+3].split(": ")[1].rstrip()
        go = graph.find_one("ontology", "name", go1)
        # print(i,go1,namespace,name)

    if "def: " in a[i]:
        definition = a[i].split("def: ")[1].rstrip()

    if "is_obsolete" in a[i]:
        num = 1

    if num == 0:

        if "is_a:" in a[i] and "GO:" in a[i]:
            go2 = a[i].split()[1].rstrip()

            # count+=1
            # save+=str(count)+"\t"+go1+"\tis_a\t"+go2+"\t"+namespace+"\t"+name+"\n"
            isa = graph.find_one("ontology", "name", go2)
            graph.create(Relationship(go, "is_a", isa))
            if len(namespace) > 0 and len(namespace) > 0:
                goDic[go1] = [namespace, name, definition]
            else:
                print(go1)

        # if "relationship:" in a[i]:
        #        rel=graph.find_one("ontology","name",a[i].split()[2])
        #
        #        #if i.split()[1]!="part_of":
        #        print(go1,a[i].split()[1],a[i].split()[2])
        #        graph.create(Relationship(go,a[i].split()[1],rel))


#
#
#
##
# x=""
# count=0
# tot=len(goDic)
# for i in goDic:
#    x=Node("ontology",name=i, namespace=goDic[i][1], function=goDic[i][0])#, definition=goDic[i][2])
#    graph.create(x)
#    print(count,tot)
#    count+=1


v = open("goEdgeList.txt", "w")
v.write(save)
v.close()
