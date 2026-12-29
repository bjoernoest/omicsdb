#!/usr/bin/env python3
"""Evaluate a gene network against GO annotations.

An edge counts as a true positive when both genes share at least one GO term
(optionally ignoring very general terms).  Edges are binned by value, and for
each bin the precision and the log-likelihood ratio against the overall
precision are reported -- the same idea as the likelihood scores used to
calibrate the networks.

    python evaluate_go.py network.edgelist annotations.tsv --max-term-size 500

``annotations.tsv``: two columns, ``gene<TAB>GO:xxxxxxx`` (propagate to
ancestors beforehand if wanted).
"""
import argparse
from collections import defaultdict

import numpy as np
import pandas as pd


def load_annotations(path, max_term_size=None):
    genes_of = defaultdict(set)
    terms_of = defaultdict(set)
    with open(path) as fh:
        for line in fh:
            parts = line.rstrip("\n").split("\t")
            if len(parts) >= 2 and parts[1].startswith("GO:"):
                genes_of[parts[1]].add(parts[0])
                terms_of[parts[0]].add(parts[1])
    if max_term_size:
        big = {t for t, g in genes_of.items() if len(g) > max_term_size}
        terms_of = {g: t - big for g, t in terms_of.items()}
    return {g: t for g, t in terms_of.items() if t}


def label_edges(edges, terms_of):
    """Add a boolean ``shared`` column; edges with an unannotated end are dropped."""
    known = edges["source"].isin(terms_of) & edges["target"].isin(terms_of)
    edges = edges[known].copy()
    edges["shared"] = [
        bool(terms_of[a] & terms_of[b])
        for a, b in zip(edges["source"], edges["target"])
    ]
    return edges


def binned_likelihood(edges, n_bins=10):
    edges = edges.sort_values("value", ascending=False).reset_index(drop=True)
    prior = edges["shared"].mean()
    rows = []
    for chunk in np.array_split(edges, n_bins):
        if chunk.empty:
            continue
        precision = chunk["shared"].mean()
        llr = np.log(precision / prior) if precision > 0 and prior > 0 else float("nan")
        rows.append({
            "min_value": chunk["value"].min(),
            "edges": len(chunk),
            "precision": precision,
            "log_likelihood_ratio": llr,
        })
    return prior, pd.DataFrame(rows)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("edgelist", help="TSV with columns source, target, value")
    p.add_argument("annotations")
    p.add_argument("--max-term-size", type=int, default=None,
                   help="ignore GO terms annotating more genes than this")
    p.add_argument("--bins", type=int, default=10)
    args = p.parse_args(argv)

    terms_of = load_annotations(args.annotations, args.max_term_size)
    edges = pd.read_csv(args.edgelist, sep="\t")
    labelled = label_edges(edges, terms_of)
    if labelled.empty:
        raise SystemExit("no edges with both genes annotated")
    prior, table = binned_likelihood(labelled, args.bins)
    print(f"{len(labelled)} of {len(edges)} edges evaluable; overall precision {prior:.3f}")
    print(table.to_string(index=False, float_format=lambda x: f"{x:.3f}"))


if __name__ == "__main__":
    main()
