#!/usr/bin/env python3
"""Write fetched sample metadata (sample_metadata.tsv) into `expressioninfo`.

Input is the TSV from scripts/fetch_sample_metadata.py, one row per
(species, sample) that has expression data. Steps, in one transaction:

1. Back up the table to expressioninfo_backup_<YYYYMMDD> (once per day).
2. Delete exact duplicate rows (same values in every column but id).
3. Re-key rows filed under a taxid with no expression data when their sample
   ids match one species that has it (e.g. N. crassa 367110 -> 5141), since
   the app looks metadata up by the expression taxid.
4. Existing rows: fill fields that are empty or placeholders ('false', '-',
   'NO_INFO', ...). Real values are kept. `sampleDescription` and `log2` are
   never changed: the app groups replicates by sampleDescription.
5. Samples without a row get one. Their sampleDescription is a condition
   label (tissue / genotype / condition, or the sample title without its
   replicate suffix) so replicates still group together.

Usage:
    python scripts/apply_sample_metadata.py --dry-run     # report only
    python scripts/apply_sample_metadata.py               # apply to app.db
    python scripts/apply_sample_metadata.py --db /appdata/app.db --tsv meta.tsv
"""
import argparse
import csv
import datetime
import json
import re
import sqlite3
import sys
from collections import defaultdict

PLACEHOLDERS = {"", "false", "-", "no_info", "unknown", "no description", "missing",
                "none", "na", "n/a", "not applicable"}
FIELDS = ["array", "experiment", "sampleName", "sampleDescription", "log2", "tissue",
          "ecotype", "location", "growth_condition", "other"]
# Trailing replicate markers: ", replicate 2", "_rep1", " (R3)", " #1", "-2".
# A bare number needs a separator and at most 2 digits, so strain names like
# "WT-2489" survive.
REPLICATE_RE = re.compile(
    r"(?:(?:^|[\s,;:_\-.#(]+)(?:bio(?:logical)?\s*)?(?:rep(?:licate)?|r)\s*[-_.#]?\s*\d+\)?"
    r"|[\s_\-.#]+\d{1,2})$", re.I)
ACCESSION_RE = re.compile(r"^(SAM[NED][A-Z]?\d+|[SED]R[RSXP]\d+|GSM\d+)$")


def is_placeholder(v):
    return v is None or str(v).strip().lower() in PLACEHOLDERS


def uninformative_name(name, sample):
    """sampleName that is just an accession (the sample's own, or a BioSample id)."""
    return is_placeholder(name) or name == sample or bool(ACCESSION_RE.match(name.strip()))


def group_label(m):
    parts = []
    for k in ("tissue", "genotype", "condition"):
        for v in m[k].split("; "):
            if v and v.lower() not in (p.lower() for p in parts):
                parts.append(v)
    if parts and (m["tissue"] or m["condition"]):
        return ", ".join(parts)
    title = m["sample_title"] or m["experiment_title"] or m["sample"]
    stripped = REPLICATE_RE.sub("", title).strip(" ,;:_-")
    return stripped or title


def other_json(m):
    attrs = {k: v for k, v in json.loads(m["attributes"] or "{}").items()
             if not k.startswith("_")}
    info = {k: m[k] for k in ("source", "study", "bioproject", "biosample", "experiment",
                              "organism", "study_title", "library_strategy", "library_layout")
            if m.get(k)}
    if attrs:
        info["attributes"] = attrs
    return json.dumps(info, ensure_ascii=False, sort_keys=True)


def values_for(m):
    """Column values the metadata offers for an expressioninfo row."""
    platform = m["instrument"] or m["platform"]
    return {
        "array": platform,
        "experiment": m["study"].split("; ")[0],
        "sampleName": m["sample_title"],
        "tissue": m["tissue"],
        "ecotype": m["genotype"],
        "growth_condition": m["condition"],
        "other": other_json(m),
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--db", default="app.db")
    ap.add_argument("--tsv", default="sample_metadata.tsv")
    ap.add_argument("--dry-run", action="store_true", help="report changes, write nothing")
    args = ap.parse_args()

    meta = {}
    with open(args.tsv, encoding="utf-8") as f:
        for m in csv.DictReader(f, delimiter="\t"):
            meta[(int(m["species"]), m["sample"])] = m
    expr_species = {sp for sp, _ in meta}
    species_of_sample = defaultdict(set)
    for sp, s in meta:
        species_of_sample[s].add(sp)

    con = sqlite3.connect(args.db)
    con.row_factory = sqlite3.Row
    stats = defaultdict(int)

    # 1. backup
    backup = "expressioninfo_backup_" + datetime.date.today().strftime("%Y%m%d")
    if not args.dry_run:
        exists = con.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
                             (backup,)).fetchone()
        if not exists:
            con.execute("CREATE TABLE %s AS SELECT * FROM expressioninfo" % backup)
            print("backed up expressioninfo to %s" % backup)
        else:
            print("backup %s already exists, keeping it" % backup)

    # 2. exact duplicates
    cols = ", ".join("COALESCE(%s, '')" % c for c in ["species", "sample"] + FIELDS)
    dupes = con.execute("SELECT id FROM expressioninfo WHERE id NOT IN "
                        "(SELECT MIN(id) FROM expressioninfo GROUP BY %s)" % cols).fetchall()
    stats["duplicate rows deleted"] = len(dupes)
    if not args.dry_run:
        con.executemany("DELETE FROM expressioninfo WHERE id = ?", [(r["id"],) for r in dupes])

    # 3. re-key rows under taxids that have no expression data
    rekeys = defaultdict(lambda: defaultdict(int))
    for r in con.execute("SELECT id, species, sample FROM expressioninfo").fetchall():
        if r["species"] in expr_species:
            continue
        targets = species_of_sample.get(r["sample"], set())
        if len(targets) == 1:
            new = next(iter(targets))
            rekeys[(r["species"], new)]["rows"] += 1
            if not args.dry_run:
                con.execute("UPDATE expressioninfo SET species = ? WHERE id = ?", (new, r["id"]))
    for (old, new), d in sorted(rekeys.items()):
        stats["re-keyed %s -> %s" % (old, new)] = d["rows"]

    # Rows as they stand after steps 2-3 (in dry-run, simulate them).
    rows = defaultdict(list)
    deleted = {r["id"] for r in dupes}
    remap = {}
    if args.dry_run:
        for r in con.execute("SELECT id, species, sample FROM expressioninfo"):
            if r["species"] not in expr_species and len(species_of_sample.get(r["sample"], ())) == 1:
                remap[r["id"]] = next(iter(species_of_sample[r["sample"]]))
    for r in con.execute("SELECT * FROM expressioninfo").fetchall():
        if r["id"] in deleted and args.dry_run:
            continue
        sp = remap.get(r["id"], r["species"])
        rows[(sp, r["sample"])].append(dict(r))

    # 4./5. fill and insert
    filled = defaultdict(int)
    inserts = []
    for key, m in sorted(meta.items()):
        if m["found"] != "yes":
            stats["samples without metadata"] += 1
            continue
        offer = values_for(m)
        if key in rows:
            for row in rows[key]:
                changes = {}
                for col, val in offer.items():
                    if not val:
                        continue
                    cur = row.get(col)
                    if col == "sampleName":
                        replace = uninformative_name(cur or "", key[1])
                    else:
                        replace = is_placeholder(cur)
                    if replace and cur != val:
                        changes[col] = val
                # A missing group label would hide the sample from the plots.
                if is_placeholder(row.get("sampleDescription")):
                    changes["sampleDescription"] = group_label(m)
                if changes:
                    stats["existing rows updated"] += 1
                    for c in changes:
                        filled[c] += 1
                    if not args.dry_run:
                        con.execute("UPDATE expressioninfo SET %s WHERE id = ?"
                                    % ", ".join("%s = ?" % c for c in changes),
                                    list(changes.values()) + [row["id"]])
        else:
            vals = dict(offer)
            vals["sampleName"] = vals["sampleName"] or key[1]
            vals["sampleDescription"] = group_label(m)
            vals["tissue"] = vals["tissue"] or "unknown"
            vals["log2"] = 0          # same as every existing row
            inserts.append((key[0], key[1], vals))

    stats["rows inserted"] = len(inserts)
    if not args.dry_run:
        cols = ["species", "sample"] + FIELDS
        con.executemany(
            "INSERT INTO expressioninfo (%s) VALUES (%s)" % (", ".join(cols), ", ".join("?" * len(cols))),
            [[sp, s] + [v.get(c) for c in FIELDS] for sp, s, v in inserts])
        con.commit()
    con.close()

    print(("DRY RUN - nothing written\n" if args.dry_run else "") + "\n".join(
        "%-35s %d" % (k, v) for k, v in stats.items()))
    if filled:
        print("fields filled in existing rows: " +
              ", ".join("%s %d" % (c, n) for c, n in sorted(filled.items())))
    if inserts:
        groups = defaultdict(int)
        for sp, _, v in inserts:
            groups[(sp, v["sampleDescription"])] += 1
        print("\nnew rows by species / group label (first 30):")
        for (sp, label), n in sorted(groups.items())[:30]:
            print("  %-7s %3d  %s" % (sp, n, label[:90]))


if __name__ == "__main__":
    main()
