#!/usr/bin/env python3
"""Turn a FASTA file into the bgzip + .fai + .gzi triple the app reads.

The app (app/utils/seqfiles.py) opens `<SPECIES_ROOT>/<tax_id>/<name>.gz` with
pysam, which needs `<name>.gz.fai` and `<name>.gz.gzi` next to it. Neo4j stores
the path of the `.fai`, so name the output after that record.

Optional --rewrite 'REGEX=>REPLACEMENT' edits the first word of each header,
for FASTA files whose ids differ from the Neo4j `peptideName`
(e.g. 'g1.t1' -> 'g1.1':  --rewrite '\\.t(\\d+)$=>.\\1').

    python prepare_species_fasta.py in.fasta data/species/69332/69332_peptide_x.fa.gz \\
        --rewrite '\\.t(\\d+)$=>.\\1'
"""
import argparse
import gzip
import os
import re
import sys
import tempfile

import pysam


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("fasta", help="input FASTA (plain or .gz)")
    ap.add_argument("output", help="output path ending in .gz")
    ap.add_argument("--rewrite", help="REGEX=>REPLACEMENT applied to the first header word")
    args = ap.parse_args()
    if not args.output.endswith(".gz"):
        sys.exit("output must end in .gz")

    pattern = repl = None
    if args.rewrite:
        pattern, repl = args.rewrite.split("=>", 1)
        pattern = re.compile(pattern)

    opener = gzip.open if args.fasta.endswith(".gz") else open
    os.makedirs(os.path.dirname(os.path.abspath(args.output)), exist_ok=True)
    seen, n = set(), 0
    with tempfile.NamedTemporaryFile("w", suffix=".fa", delete=False) as tmp:
        with opener(args.fasta, "rt") as fh:
            for line in fh:
                if line.startswith(">"):
                    head, _, rest = line[1:].rstrip("\n").partition(" ")
                    if pattern:
                        head = pattern.sub(repl, head)
                    if head in seen:
                        sys.exit(f"duplicate sequence id after rewrite: {head}")
                    seen.add(head)
                    n += 1
                    line = ">" + head + (" " + rest if rest else "") + "\n"
                tmp.write(line)
    try:
        pysam.tabix_compress(tmp.name, args.output, force=True)
    finally:
        os.unlink(tmp.name)
    pysam.faidx(args.output)
    for ext in ("", ".fai", ".gzi"):
        if not os.path.exists(args.output + ext):
            sys.exit(f"missing {args.output + ext}")
    print(f"{n} sequences -> {args.output} (+ .fai, .gzi)")


if __name__ == "__main__":
    main()
