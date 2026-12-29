#!/usr/bin/env python3
"""Literature co-citation network from a UniProt proteome table.

Genes cited by the same PubMed article are linked; an article citing n genes
contributes weight 1/n, and articles citing more than ``--max-genes`` genes
are ignored.  Input is a UniProt TSV export with the columns
"Gene names  (ordered locus )", "PubMed ID" and (optionally) "Mapped PubMed ID".
"""
import argparse
from collections import defaultdict
from itertools import combinations

import pandas as pd

LOCUS = "Gene names  (ordered locus )"


def genes_per_article(table):
    articles = defaultdict(set)
    for _, row in table.iterrows():
        locus = row.get(LOCUS)
        if not isinstance(locus, str) or not locus.strip():
            continue
        gene = locus.split()[0]
        for col in ("PubMed ID", "Mapped PubMed ID"):
            ids = row.get(col)
            if isinstance(ids, str):
                for pmid in ids.split(";"):
                    if pmid.strip():
                        articles[pmid.strip()].add(gene)
    return articles


def cocitation_edges(articles, max_genes=100):
    weights = defaultdict(float)
    for genes in articles.values():
        if 1 < len(genes) < max_genes:
            for a, b in combinations(sorted(genes), 2):
                weights[(a, b)] += 1.0 / len(genes)
    return weights


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("uniprot_tsv")
    p.add_argument("-o", "--output", required=True)
    p.add_argument("--max-genes", type=int, default=100)
    args = p.parse_args(argv)

    table = pd.read_csv(args.uniprot_tsv, sep="\t")
    edges = cocitation_edges(genes_per_article(table), args.max_genes)
    with open(args.output, "w") as out:
        out.write("source\ttarget\trel_type\tvalue\n")
        for (a, b), w in edges.items():
            out.write(f"{a}\t{b}\tcocitation\t{w:.6g}\n")
    print(f"{len(edges)} edges written to {args.output}")


if __name__ == "__main__":
    main()
