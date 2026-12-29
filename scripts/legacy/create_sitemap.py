import os
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Tue Jun 18 21:11:15 2019

@author: oesthans
"""
from collections import defaultdict
from neo4j import GraphDatabase

from sqlalchemy import create_engine
engine = create_engine(os.environ['DATABASE_URL'])

driver = GraphDatabase.driver(os.environ.get('NEO4J_URI', 'bolt://localhost:7687'), auth=(os.environ.get('NEO4J_USER', 'neo4j'), os.environ.get('NEO4J_PASSWORD', 'neo4j')))


def get_db():
    neo4j_db = driver.session()
    return neo4j_db



query_species = """
MATCH (g:gene) return distinct(g.species) as tax_id LIMIT 10
"""

query = """
MATCH (g:gene {tax_id:$tax_id}) return g.name as name, g.species as tax_id
"""
db = get_db()

species = db.run(query_species).data()
#83333
species= ["28502","4615","59689","3702","4686","84609","161934","3708","3716","3483","264402","81985","4072","3649","69332","63459","3055","3827","85681","2711","13443","49390","3659","2762"]
 
 
species = ["57918","3847","3635","29730","4232","4513","4006","34305","3750","3983","3197","3880","4641","4097","39947","242159"]
species = ["70448","3218","3760","559292","284812","88036","4555","4081","4113","4558","3562","3641","29760","3067","381124"]
 
 

for tax_id in species:
    sitemap = ['<?xml version="1.0" encoding="utf-8" standalone="yes" ?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    tax_id = tax_id["tax_id"]
    sitemap_dic = defaultdict(list)

    #tax_id = tax_id["tax_id"]
    data = db.run(query, tax_id = tax_id)
    print(tax_id)
    count = 1
    sitemap_count = 0
    for i in data:
        count += 1
        if tax_id!=None and tax_id!="3649":
            sitemap_dic[tax_id].append('<url><loc>https://omicsdb.org/species/' + \
                str(i['tax_id'])+'/'+i['name']+'</loc></url>')
                

    count=0 
    sitemap_count =0
    sitemap = [
                '<?xml version="1.0" encoding="utf-8" standalone="yes" ?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for j in sitemap_dic[tax_id]:
        sitemap.append(j)
        count+=1
        if count % 48000 == 0:
            print(tax_id,sitemap_count)
            sitemap_count += 1
            sitemap.append('</urlset>')

            v = open('/home/oesthans/Documents/omicsdb/app/static/sitemap_'+str(tax_id)+"_"+str(sitemap_count)+'.xml', 'w')
            v.write('\n'.join(sitemap))
            v.close()
            sitemap = [
                '<?xml version="1.0" encoding="utf-8" standalone="yes" ?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']

    sitemap_count += 1
    sitemap.append('</urlset>')
    v = open('/home/oesthans/Documents/omicsdb/app/static/sitemap_'+str(tax_id)+"_"+str(sitemap_count)+'.xml', 'w')
    v.write('\n'.join(sitemap))
    v.close()

db.close()




sitemap_index = [
    '<?xml version="1.0" encoding="UTF-8"?><sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']

import glob

files = glob.glob("*.xml")
for i in files:
    sitemap_index.append("<sitemap><loc>http://www.omicsdb.org/static/" +
                         str(i.split("/")[-1])+"</loc></sitemap>")
sitemap_index.append("</sitemapindex>")

v = open('sitemap_index.xml', 'w')
v.write('\n'.join(sitemap_index))
v.close()
