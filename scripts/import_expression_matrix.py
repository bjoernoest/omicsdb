#!/usr/bin/env python3
"""Import a genes x samples expression matrix into the `expression` table.

The matrix is tab-separated: a header row with sample ids (first cell blank
or "-"), then one row per gene. Rows are written as (species, accession, exp,
sample), the layout app/models.py reads. Sample descriptions are *not* written
here; fetch and apply them afterwards with fetch_sample_metadata.py and
apply_sample_metadata.py.

Gene ids in the matrix must equal the `transcriptName` of the genes in Neo4j
(the gene page asks for expression by transcriptName). Two helpers:

  --accessions FILE   keep only ids listed in FILE (one per line)
  --expand FILE       TSV `matrix_id<TAB>accession`; a matrix id may map to
                      several accessions (e.g. a locus to all its isoforms),
                      each of which receives the locus-level values. Ids not
                      in FILE are dropped.

Examples:
    python import_expression_matrix.py tpm.exp --species 242507 --db app.db \\
        --accessions transcripts.txt --replace
    python import_expression_matrix.py normalized.csv --species 3702 --db app.db \\
        --expand locus_to_transcript.tsv --strip-suffix .htseq --replace

--replace first deletes the species' existing expression rows, so a run can be
repeated. --max-genes limits the load, for building a small test database.
"""
import argparse
import math
import sqlite3
import sys
import time

CREATE = """
CREATE TABLE IF NOT EXISTS expression (
    id INTEGER PRIMARY KEY,
    species INTEGER,
    accession VARCHAR(12),
    exp FLOAT,
    sample VARCHAR(12)
)"""
# Gene lookups use (species, accession, sample). Group/sample queries read all
# genes of a sample, so that index also carries accession and exp: the query is
# then answered from the index alone (about 4x faster than table lookups).
INDEXES = {
    "ix_expression_species_accession": "species, accession, sample",
    "ix_expression_sample_cov": "species, sample, accession, exp",
}
OBSOLETE_INDEXES = ["ix_expression_species_sample"]


def read_set(path):
    with open(path) as fh:
        return {line.strip() for line in fh if line.strip()}


def read_map(path):
    mapping = {}
    with open(path) as fh:
        for line in fh:
            parts = line.rstrip("\n").split("\t")
            if len(parts) >= 2 and parts[0] and parts[1]:
                targets = mapping.setdefault(parts[0], [])
                if parts[1] not in targets:
                    targets.append(parts[1])
    return mapping


def rows(path, species, targets, strip_suffix, max_genes):
    """Yield (species, accession, value, sample) and a stats dict at the end."""
    stats = {"genes_in": 0, "genes_kept": 0, "values": 0, "samples": 0}
    with open(path) as fh:
        header = fh.readline().rstrip("\n").split("\t")
        samples = [h.strip().strip('"') for h in header[1:]]
        if strip_suffix:
            samples = [s[:-len(strip_suffix)] if s.endswith(strip_suffix) else s for s in samples]
        stats["samples"] = len(samples)
        for line in fh:
            parts = line.rstrip("\n").split("\t")
            gene = parts[0].strip().strip('"')
            stats["genes_in"] += 1
            accessions = targets(gene)
            if not accessions:
                continue
            stats["genes_kept"] += 1
            if max_genes and stats["genes_kept"] > max_genes:
                break
            for sample, raw in zip(samples, parts[1:]):
                if raw in ("", "NA", "NaN", "nan"):
                    continue
                value = float(raw)
                if math.isnan(value) or math.isinf(value):
                    continue
                for acc in accessions:
                    yield (species, acc, value, sample)
                    stats["values"] += 1
    rows.stats = stats


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("matrix")
    ap.add_argument("--species", type=int, required=True, help="NCBI taxid (matches Neo4j Species.tax_id)")
    ap.add_argument("--db", default="app.db")
    ap.add_argument("--accessions", help="keep only these ids")
    ap.add_argument("--expand", help="TSV matrix_id -> accession (one or more per id)")
    ap.add_argument("--strip-suffix", default="", help="remove this suffix from sample ids, e.g. .htseq")
    ap.add_argument("--replace", action="store_true", help="delete the species' existing rows first")
    ap.add_argument("--max-genes", type=int, default=0)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    if args.expand:
        mapping = read_map(args.expand)
        targets = lambda g: mapping.get(g)
    elif args.accessions:
        keep = read_set(args.accessions)
        targets = lambda g: [g] if g in keep else None
    else:
        targets = lambda g: [g]

    con = None if args.dry_run else sqlite3.connect(args.db, timeout=120)
    if con:
        con.execute("PRAGMA journal_mode=DELETE")
        con.execute(CREATE)
    started = time.time()
    batch, total = [], 0
    insert = "INSERT INTO expression (species, accession, exp, sample) VALUES (?,?,?,?)"
    if not args.dry_run:
        con.execute("BEGIN")
        if args.replace:
            n = con.execute("DELETE FROM expression WHERE species=?", (args.species,)).rowcount
            print(f"deleted {n} existing rows for species {args.species}", file=sys.stderr)
    for r in rows(args.matrix, args.species, targets, args.strip_suffix, args.max_genes):
        total += 1
        if args.dry_run:
            continue
        batch.append(r)
        if len(batch) >= 200000:
            con.executemany(insert, batch)
            batch = []
            print(f"  {total:,} rows ({time.time() - started:.0f}s)", file=sys.stderr)
    s = rows.stats
    if args.dry_run:
        print(f"[dry run] {s['genes_kept']}/{s['genes_in']} genes kept, {s['samples']} samples, {total:,} rows")
        return
    if batch:
        con.executemany(insert, batch)
    for name, cols in INDEXES.items():
        con.execute(f"CREATE INDEX IF NOT EXISTS {name} ON expression ({cols})")
    for name in OBSOLETE_INDEXES:
        con.execute(f"DROP INDEX IF EXISTS {name}")
    con.commit()
    con.execute("ANALYZE expression")
    con.commit()
    print(f"species {args.species}: {s['genes_kept']}/{s['genes_in']} genes kept, "
          f"{s['samples']} samples, {total:,} rows in {time.time() - started:.0f}s")


if __name__ == "__main__":
    main()
