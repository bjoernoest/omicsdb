# Network preparation

Scripts for building and checking the co-expression and literature networks
that are loaded into OmicsDB. They are independent of the web app.

| Script | Purpose |
|---|---|
| `hrr.py` | Expression matrix → Pearson → Mutual Rank network (`rel_type=MR`, `value=1/MR`). |
| `evaluate_go.py` | Score a network against GO annotations (shared-term precision and log-likelihood ratio per value bin). |
| `cocitation.py` | PubMed co-citation network from a UniProt proteome export. |

```bash
pip install -r requirements.txt
python hrr.py expression.tsv -o network.edgelist --top-n 50 --max-mr 50
python evaluate_go.py network.edgelist go_annotations.tsv --max-term-size 500
python -m pytest tests
```

`hrr.py` builds the full gene × gene correlation matrix in memory
(about 8 bytes × n² ), so very large matrices (> ~40,000 genes) need
filtering first.

**MR formula.** The original script used `sqrt(r_ij + r_ji + 1)`, a
precedence slip for the product. The default here is the standard
`sqrt(r_ij · r_ji)`; use `--legacy` to reproduce the networks already in the
database. The cutoffs and construction method used per species differ and are
recorded in the database (`relationship.method`, `relationship.value`).

Loading an edge list into Neo4j is done by `app/utils` / the import code on
this branch; the files written here use the columns `source target rel_type value`.
