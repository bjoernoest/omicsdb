import io
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import cocitation, evaluate_go, hrr  # noqa: E402


def synthetic(n_modules=4, per_module=10, samples=40, seed=0):
    rng = np.random.default_rng(seed)
    rows, names = [], []
    for m in range(n_modules):
        signal = rng.normal(size=samples)
        for g in range(per_module):
            rows.append(signal + 0.3 * rng.normal(size=samples))
            names.append(f"M{m}_G{g}")
    return pd.DataFrame(rows, index=names, columns=[f"s{i}" for i in range(samples)])


def test_mutual_rank_edges_stay_within_modules():
    edges = hrr.build_network(synthetic(), top_n=9, max_mr=10)
    assert edges
    assert all(a.split("_")[0] == b.split("_")[0] for a, b, _ in edges)
    assert all(mr >= 1 for _, _, mr in edges)


def test_edgelist_format_and_inverse_mr():
    buf = io.StringIO()
    hrr.write_edgelist([("a", "b", 4.0)], buf)
    assert buf.getvalue().splitlines() == ["source\ttarget\trel_type\tvalue", "a\tb\tMR\t0.25"]


def test_legacy_formula_differs():
    df = synthetic()
    std = {(a, b): m for a, b, m in hrr.build_network(df, 9, 100)}
    old = {(a, b): m for a, b, m in hrr.build_network(df, 9, 100, legacy=True)}
    assert std.keys() == old.keys() and std != old


def test_go_evaluation_ranks_true_edges_higher():
    terms = {f"M{m}_G{g}": {f"GO:{m:07d}"} for m in range(4) for g in range(10)}
    edges = pd.DataFrame(
        [(a, b, m) for a, b, m in hrr.build_network(synthetic(), 9, 10)],
        columns=["source", "target", "value"],
    )
    edges["value"] = 1 / edges["value"]
    labelled = evaluate_go.label_edges(edges, terms)
    assert labelled["shared"].all()


def test_cocitation_weights():
    table = pd.DataFrame({hrr and cocitation.LOCUS: ["A", "B", "C"],
                          "PubMed ID": ["1;2", "1", "2"]})
    edges = cocitation.cocitation_edges(cocitation.genes_per_article(table))
    assert edges[("A", "B")] == 0.5 and edges[("A", "C")] == 0.5
