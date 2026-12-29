#!/usr/bin/env python3
"""Look up public metadata for every expression sample in the app DB.

Each distinct (species, sample) in the `expression` table is resolved by its
id type:

  SRR / ERR / DRR runs  -> NCBI SRA (efetch db=sra, XML): experiment, sample
                           and study titles, library info, BioSample attributes
  GSM accessions        -> NCBI GEO (acc.cgi SOFT text): title, source,
                           characteristics, platform, series
  *.CEL files           -> PLEXdb (offline): the existing `expressioninfo`
                           row is carried over

Nothing in the database is changed. Results go to a TSV (one row per sample)
with normalised tissue / genotype / condition columns, plus the full attribute
set as JSON. Raw responses are cached, so re-runs only fetch what is missing.

Usage:
    python scripts/fetch_sample_metadata.py                      # app.db -> sample_metadata.tsv
    python scripts/fetch_sample_metadata.py --db /appdata/app.db --out meta.tsv
    NCBI_API_KEY=... python scripts/fetch_sample_metadata.py     # 10 req/s instead of 3
"""
import argparse
import csv
import json
import os
import re
import sqlite3
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

EUTILS = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi"
GEO = "https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi"
USER_AGENT = "omicsdb-metadata/1.0"
API_KEY = os.environ.get("NCBI_API_KEY")
MIN_INTERVAL = 0.11 if API_KEY else 0.35   # NCBI: 10 resp. 3 requests/s

RUN_RE = re.compile(r"^[SED]RR\d+$")
GSM_RE = re.compile(r"^GSM\d+$")

# Attribute keys (lower-cased) folded into the normalised columns, in priority
# order. Everything is kept in `attributes` regardless.
TISSUE_KEYS = ["tissue", "tissue_type", "tissue type", "organism part", "organism_part",
               "cell type", "cell_type", "plant structure"]
# (source_name is not used for tissue: in GEO it often describes the labelled
# extract, e.g. "Total RNA from ... labeled with Cy5". It stays in attributes.)
GENOTYPE_KEYS = ["cultivar", "ecotype", "strain", "genotype", "variety", "isolate",
                 "accession", "breed", "genetic background", "line"]
CONDITION_KEYS = ["treatment", "growth condition", "growth_condition", "condition",
                  "stress", "infection", "time", "time point", "timepoint", "age",
                  "dev_stage", "developmental stage", "development stage"]
# INSDC bookkeeping attributes, not sample metadata.
NOISE = re.compile(r"^(ena-|insdc |external id|submitter id|sra accession)", re.I)

COLUMNS = ["species", "sample", "id_type", "source", "found", "organism", "taxid",
           "study", "bioproject", "experiment", "biosample", "sample_title",
           "experiment_title", "study_title", "description", "tissue", "genotype",
           "condition", "library_strategy", "library_source", "library_layout",
           "platform", "instrument", "attributes"]

_last_request = [0.0]


def fetch(url, data=None, retries=4):
    """GET/POST with NCBI rate limiting and retry on transient errors."""
    for attempt in range(retries):
        wait = MIN_INTERVAL - (time.time() - _last_request[0])
        if wait > 0:
            time.sleep(wait)
        _last_request[0] = time.time()
        req = urllib.request.Request(url, data=data, headers={"User-Agent": USER_AGENT})
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                return r.read()
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            code = getattr(e, "code", None)
            if code is not None and code < 500 and code != 429:
                raise
            if attempt == retries - 1:
                raise
            time.sleep(2 ** attempt * 3)


def pick(attrs, keys):
    lower = {k.lower(): v for k, v in attrs.items()}
    vals = []
    for k in keys:
        v = lower.get(k)
        if v and v not in vals and v.lower() not in ("missing", "not applicable", "na", "n/a",
                                                    "not collected", "unknown", "none", "-"):
            vals.append(v)
    return "; ".join(vals)


def normalise(rec):
    attrs = rec.get("attributes", {})
    rec["tissue"] = pick(attrs, TISSUE_KEYS)
    rec["genotype"] = pick(attrs, GENOTYPE_KEYS)
    rec["condition"] = pick(attrs, CONDITION_KEYS)
    return rec


# ---------------------------------------------------------------- SRA runs

def fetch_sra(runs, cache_dir, batch=150):
    """Return {run: record} for SRR/ERR/DRR accessions."""
    out = {}
    todo = []
    for run in runs:
        path = os.path.join(cache_dir, "sra", run + ".xml")
        if os.path.exists(path):
            out.update(parse_sra(open(path, "rb").read(), wanted={run}))
        else:
            todo.append(run)
    for i in range(0, len(todo), batch):
        chunk = todo[i:i + batch]
        print("  SRA %d-%d of %d" % (i + 1, i + len(chunk), len(todo)), flush=True)
        params = {"db": "sra", "id": ",".join(chunk), "retmode": "xml"}
        if API_KEY:
            params["api_key"] = API_KEY
        xml = fetch(EUTILS, data=urllib.parse.urlencode(params).encode())
        recs = parse_sra(xml, wanted=set(chunk))
        out.update(recs)
        # Cache per run: each run's package re-serialised on its own.
        root = ET.fromstring(xml)
        for pkg in root.findall("EXPERIMENT_PACKAGE"):
            for run_el in pkg.iter("RUN"):
                acc = run_el.get("accession")
                if acc in chunk:
                    wrapper = ET.Element("EXPERIMENT_PACKAGE_SET")
                    wrapper.append(pkg)
                    with open(os.path.join(cache_dir, "sra", acc + ".xml"), "wb") as f:
                        f.write(ET.tostring(wrapper))
        for acc in chunk:
            if acc not in recs:   # cache misses too, as an empty set
                with open(os.path.join(cache_dir, "sra", acc + ".xml"), "wb") as f:
                    f.write(b"<EXPERIMENT_PACKAGE_SET/>")
    return out


def parse_sra(xml, wanted):
    out = {}
    root = ET.fromstring(xml)
    for pkg in root.findall("EXPERIMENT_PACKAGE"):
        exp = pkg.find("EXPERIMENT")
        sample = pkg.find("SAMPLE")
        study = pkg.find("STUDY")
        lib = exp.find("DESIGN/LIBRARY_DESCRIPTOR") if exp is not None else None
        attrs = {}
        if sample is not None:
            for a in sample.iter("SAMPLE_ATTRIBUTE"):
                tag, val = (a.findtext("TAG") or "").strip(), (a.findtext("VALUE") or "").strip()
                if tag and val and not NOISE.match(tag):
                    attrs[tag] = val
        biosample = ""
        if sample is not None:
            for ext in sample.iter("EXTERNAL_ID"):
                if ext.get("namespace") == "BioSample":
                    biosample = ext.text or ""
        bioproject = ""
        if study is not None:
            for ext in study.iter("EXTERNAL_ID"):
                if ext.get("namespace") == "BioProject":
                    bioproject = ext.text or ""
        platform_el = exp.find("PLATFORM") if exp is not None else None
        platform = instrument = ""
        if platform_el is not None and len(platform_el):
            platform = platform_el[0].tag
            instrument = platform_el[0].findtext("INSTRUMENT_MODEL") or ""
        base = {
            "source": "NCBI SRA", "found": "yes",
            "organism": sample.findtext("SAMPLE_NAME/SCIENTIFIC_NAME") if sample is not None else "",
            "taxid": sample.findtext("SAMPLE_NAME/TAXON_ID") if sample is not None else "",
            "study": study.get("accession") if study is not None else "",
            "bioproject": bioproject,
            "experiment": exp.get("accession") if exp is not None else "",
            "biosample": biosample or (sample.get("accession") if sample is not None else ""),
            "sample_title": sample.findtext("TITLE") if sample is not None else "",
            "experiment_title": exp.findtext("TITLE") if exp is not None else "",
            "study_title": study.findtext("DESCRIPTOR/STUDY_TITLE") if study is not None else "",
            "description": (sample.findtext("DESCRIPTION") if sample is not None else "") or "",
            "library_strategy": lib.findtext("LIBRARY_STRATEGY") if lib is not None else "",
            "library_source": lib.findtext("LIBRARY_SOURCE") if lib is not None else "",
            "library_layout": (lib.find("LIBRARY_LAYOUT")[0].tag
                               if lib is not None and lib.find("LIBRARY_LAYOUT") is not None
                               and len(lib.find("LIBRARY_LAYOUT")) else ""),
            "platform": platform, "instrument": instrument,
            "attributes": attrs,
        }
        for run_el in pkg.iter("RUN"):
            acc = run_el.get("accession")
            if acc in wanted:
                out[acc] = dict(base)
    return out


# ---------------------------------------------------------------- GEO GSMs

def fetch_geo(gsms, cache_dir):
    out = {}
    for n, gsm in enumerate(gsms, 1):
        path = os.path.join(cache_dir, "geo", gsm + ".soft")
        if os.path.exists(path):
            text = open(path, encoding="utf-8", errors="replace").read()
        else:
            if n % 25 == 1:
                print("  GEO %d of %d" % (n, len(gsms)), flush=True)
            raw = fetch(GEO + "?" + urllib.parse.urlencode(
                {"acc": gsm, "targ": "self", "form": "text", "view": "brief"}))
            text = raw.decode("utf-8", errors="replace")
            with open(path, "w", encoding="utf-8") as f:
                f.write(text)
        out[gsm] = parse_soft(text)
    return out


def parse_soft(text):
    fields = {}
    for line in text.splitlines():
        if line.startswith("!Sample_") and " = " in line:
            key, val = line[len("!Sample_"):].split(" = ", 1)
            fields.setdefault(key, []).append(val.strip())
    if "geo_accession" not in fields:
        return {"source": "NCBI GEO", "found": "no", "attributes": {}}
    attrs = {}
    for key in ("characteristics_ch1", "characteristics_ch2"):
        for val in fields.get(key, []):
            if ":" in val:
                k, v = val.split(":", 1)
                attrs.setdefault(k.strip(), v.strip())
            else:
                attrs.setdefault(key, val)
    for key in ("source_name_ch1", "treatment_protocol_ch1", "growth_protocol_ch1"):
        if fields.get(key):
            attrs.setdefault(key.replace("_ch1", ""), fields[key][0])
    if fields.get("source_name_ch2"):   # two-colour arrays: keep the reference too
        attrs.setdefault("source_name_ch2", fields["source_name_ch2"][0])
    first = lambda k: (fields.get(k) or [""])[0]
    return {
        "source": "NCBI GEO", "found": "yes",
        "organism": first("organism_ch1"), "taxid": first("taxid_ch1"),
        "study": "; ".join(fields.get("series_id", [])),
        "sample_title": first("title"),
        "description": " ".join(fields.get("description", [])),
        "library_strategy": first("library_strategy"),
        "library_source": first("molecule_ch1"),
        "platform": first("platform_id"),
        "instrument": first("instrument_model"),
        "attributes": attrs,
    }


# ------------------------------------------------------------- PLEXdb CELs

def existing_info(con):
    rows = con.execute("SELECT species, sample, experiment, sampleName, sampleDescription, "
                       "tissue, array FROM expressioninfo").fetchall()
    info = {}
    for species, sample, experiment, name, descr, tissue, array in rows:
        info[(species, sample)] = (experiment, name, descr, tissue, array)
    return info


def plexdb_record(prev):
    if prev is None:
        return {"source": "PLEXdb (offline)", "found": "no", "attributes": {}}
    experiment, name, descr, tissue, array = prev
    attrs = {}
    # PLEXdb descriptions look like "strain=PH-1|growth condition=CMC".
    for part in (descr or "").split("|"):
        if "=" in part:
            k, v = part.split("=", 1)
            attrs[k.strip()] = v.strip()
    if tissue and tissue not in ("-", "unknown", "Unknown", "NO_INFO"):
        attrs.setdefault("tissue", tissue)
    return {
        "source": "PLEXdb via old expressioninfo", "found": "yes",
        "study": experiment or "", "sample_title": name or "",
        "description": descr or "", "platform": (array or "").strip(" -"),
        "attributes": attrs,
    }


# ------------------------------------------------------------------- main

def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--db", default="app.db", help="SQLite DB with the expression table")
    ap.add_argument("--out", default="sample_metadata.tsv", help="output TSV")
    ap.add_argument("--cache", default=".metadata_cache", help="directory for raw responses")
    ap.add_argument("--species", type=int, nargs="+", help="only these taxids")
    args = ap.parse_args()

    for sub in ("sra", "geo"):
        os.makedirs(os.path.join(args.cache, sub), exist_ok=True)

    con = sqlite3.connect(args.db)
    print("collecting samples from %s ..." % args.db, flush=True)
    samples = con.execute("SELECT DISTINCT species, sample FROM expression "
                          "ORDER BY species, sample").fetchall()
    if args.species:
        samples = [s for s in samples if s[0] in args.species]
    info = existing_info(con)
    con.close()

    runs = sorted({s for _, s in samples if RUN_RE.match(s)})
    gsms = sorted({s for _, s in samples if GSM_RE.match(s)})
    print("%d samples: %d SRA runs, %d GEO samples, %d other"
          % (len(samples), len(runs), len(gsms), len(samples) - len(runs) - len(gsms)))

    sra = fetch_sra(runs, args.cache) if runs else {}
    geo = fetch_geo(gsms, args.cache) if gsms else {}

    found = {}
    with open(args.out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, COLUMNS, delimiter="\t", extrasaction="ignore")
        w.writeheader()
        for species, sample in samples:
            if RUN_RE.match(sample):
                rec = sra.get(sample) or {"source": "NCBI SRA", "found": "no", "attributes": {}}
                id_type = "sra_run"
            elif GSM_RE.match(sample):
                rec = geo.get(sample) or {"source": "NCBI GEO", "found": "no", "attributes": {}}
                id_type = "geo_sample"
            else:
                rec = plexdb_record(info.get((species, sample)))
                id_type = "cel_file" if sample.lower().endswith(".cel") else "other"
            rec = normalise(dict(rec))
            if rec.get("taxid") and str(rec["taxid"]) != str(species):
                rec["attributes"] = dict(rec["attributes"], _taxid_mismatch=rec["taxid"])
            rec.update(species=species, sample=sample, id_type=id_type)
            rec["attributes"] = json.dumps(rec["attributes"], ensure_ascii=False, sort_keys=True)
            for k in COLUMNS:
                rec[k] = re.sub(r"\s+", " ", str(rec.get(k) or "")).strip()
            w.writerow(rec)
            key = (species, rec["found"])
            found[key] = found.get(key, 0) + 1

    print("\nspecies   found  missing")
    for sp in sorted({k[0] for k in found}):
        print("%-9s %5d  %7d" % (sp, found.get((sp, "yes"), 0), found.get((sp, "no"), 0)))
    print("wrote %s" % args.out)


if __name__ == "__main__":
    main()
