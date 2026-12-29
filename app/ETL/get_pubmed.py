# -*- coding: utf-8 -*-
"""
Created on Wed Jul  4 12:18:20 2018

@author: Hansen
"""

import os
import time
from Bio import Entrez
Entrez.email = 'your.email@example.org'
Entrez.api_key = os.environ.get("NCBI_API_KEY")


def fetch_abstract(pmid):
    handle = Entrez.efetch(db='pubmed', retmode='xml', id=pmid)
    xml_data = Entrez.read(handle)["PubmedArticle"][0]
    try:
        article = xml_data['MedlineCitation']['Article']
        try:
            abstract = article['Abstract']['AbstractText'][0]
        except:
            abstract = "No abstract available"
        journal = article["ArticleDate"][0]["Year"]
        title = article["Journal"]["Title"]

        authorList = []
        for i in article["AuthorList"]:
            try:
                authorList.append(i["LastName"]+";"+i["ForeName"])
            except:
                print("-")
        authorList = "|".join(authorList)

        year = article["ArticleDate"][0]["Year"]
        day = article["ArticleDate"][0]["Day"]
        month = article["ArticleDate"][0]["Month"]

        abstract = article['Abstract']['AbstractText'][0]
        x = "\t".join([title, journal, authorList, year, day, month, abstract])
        return x
    except IndexError:
        return None


count = 0
data = open("C:/Users/Hansen/Desktop/pubmedList2.txt", "r").readlines()
x = []
for pubmed_id in data:
    time.sleep(0.12)
    print(count)
    p = fetch_abstract(pubmed_id.strip())
    if p:
        p = p.encode("cp850", "replace").decode(encoding="utf-8", errors="ignore")
        x.append(p)
        count += 1
    if count % 1000 == 0:
        v = open("pubmed_"+str(count)+".txt", "w")
        v.write("\n".join(x))
        v.close()
