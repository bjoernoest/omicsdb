#!/usr/bin/env python3
"""Build a co-expression network from an expression matrix.

Pearson correlation -> per-gene ranks -> Mutual Rank (MR) network, the method
used for the co-expression edges stored in OmicsDB (``rel_type = "MR"``,
``value = 1 / MR``).

Input : tab-separated matrix, first column gene id, remaining columns samples.
Output: tab-separated edge list ``source  target  rel_type  value``.

    python hrr.py expression.tsv -o network.edgelist --max-mr 50

Note on the MR formula
----------------------
The original in-house script computed ``sqrt(rank_ji + rank_ij + 1)`` (an
operator-precedence slip for the product).  The standard definition,
``MR = sqrt(rank_ij * rank_ji)``, is the default here.  Pass ``--legacy`` to
reproduce the values of the networks that were loaded into the database.
"""
import argparse
import sys

import numpy as np
import pandas as pd


def load_matrix(path):
    df = pd.read_csv(path, sep="\t", index_col=0, header=0)
    df = df.apply(pd.to_numeric, errors="raise")
    df = df[~df.index.duplicated(keep="first")]
    # constant rows have undefined correlation
    return df[df.std(axis=1) > 0]


def correlation(values):
    """Pearson correlation between all rows of ``values`` (genes x samples)."""
    return np.corrcoef(values)


def top_ranks(corr, top_n):
    """Row-wise rank (1 = most correlated, self excluded) for the top_n partners.

    Returns an (n_genes x n_genes) int32 array, 0 where the partner is outside
    the top_n of that gene.
    """
    n = corr.shape[0]
    c = corr.copy()
    np.fill_diagonal(c, -np.inf)
    k = min(top_n, n - 1)
    idx = np.argpartition(-c, k - 1, axis=1)[:, :k]
    order = np.take_along_axis(c, idx, axis=1).argsort(axis=1)[:, ::-1]
    idx = np.take_along_axis(idx, order, axis=1)
    ranks = np.zeros((n, n), dtype=np.int32)
    rows = np.repeat(np.arange(n), k)
    ranks[rows, idx.ravel()] = np.tile(np.arange(1, k + 1), n)
    return ranks


def mutual_rank_edges(genes, ranks, max_mr, legacy=False):
    """Yield (gene_a, gene_b, MR) for pairs ranking each other within the top list."""
    both = (ranks > 0) & (ranks.T > 0)
    i, j = np.where(np.triu(both, k=1))
    r_ij = ranks[i, j].astype(float)
    r_ji = ranks[j, i].astype(float)
    mr = np.sqrt(r_ij + r_ji + 1) if legacy else np.sqrt(r_ij * r_ji)
    keep = mr < max_mr
    for a, b, m in zip(i[keep], j[keep], mr[keep]):
        yield genes[a], genes[b], float(m)


def build_network(df, top_n=50, max_mr=50, legacy=False):
    corr = correlation(df.values)
    ranks = top_ranks(corr, top_n)
    return list(mutual_rank_edges(df.index.values, ranks, max_mr, legacy))


def write_edgelist(edges, handle):
    handle.write("source\ttarget\trel_type\tvalue\n")
    for a, b, mr in edges:
        handle.write(f"{a}\t{b}\tMR\t{1.0 / mr:.6g}\n")


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("matrix", help="expression matrix (TSV, genes x samples)")
    p.add_argument("-o", "--output", default="-", help="edge list file (default stdout)")
    p.add_argument("--top-n", type=int, default=50, help="partners ranked per gene (default 50)")
    p.add_argument("--max-mr", type=float, default=50, help="keep edges with MR below this (default 50)")
    p.add_argument("--legacy", action="store_true", help="use the original sqrt(r1+r2+1) formula")
    args = p.parse_args(argv)

    df = load_matrix(args.matrix)
    print(f"{df.shape[0]} genes x {df.shape[1]} samples", file=sys.stderr)
    edges = build_network(df, args.top_n, args.max_mr, args.legacy)
    print(f"{len(edges)} edges", file=sys.stderr)
    out = sys.stdout if args.output == "-" else open(args.output, "w")
    with out:
        write_edgelist(edges, out)


if __name__ == "__main__":
    main()
