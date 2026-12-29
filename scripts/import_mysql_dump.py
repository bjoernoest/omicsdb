#!/usr/bin/env python3
"""Import expression data from the old MySQL dump into the app's SQLite DB.

The old platform (2020) ran on MySQL; master now reads `expression` and
`expressioninfo` from SQLite (DATABASE_URL, default sqlite:///app.db).
This script streams a `mysqldump` file line by line, so the 2.5 GB dump is
never held in memory, and writes the rows into SQLite with the column layout
of app/models.py.

Only the expression tables are imported. The dump also holds the old `user`
table (emails and password hashes); it is never read.

Usage:
    python scripts/import_mysql_dump.py dbexport.sql                 # into ./app.db
    python scripts/import_mysql_dump.py dbexport.sql --db /appdata/app.db
    python scripts/import_mysql_dump.py dbexport.sql --replace       # wipe tables first
    python scripts/import_mysql_dump.py dbexport.sql --tables expressioninfo

Indexes are dropped during the load and built at the end, which is much
faster for the ~48M expression rows. Expect the result to be several GB.
"""
import argparse
import os
import re
import sqlite3
import sys
import time

# Target schema: mirrors app/models.py (columns the dump lacks stay NULL).
SCHEMA = {
    "expressioninfo": {
        "create": """
            CREATE TABLE IF NOT EXISTS expressioninfo (
                id INTEGER PRIMARY KEY,
                species INTEGER,
                array VARCHAR(12),
                experiment VARCHAR(12),
                sample VARCHAR(36),
                sampleName VARCHAR(100),
                sampleDescription VARCHAR(10000),
                log2 INTEGER,
                tissue VARCHAR(200),
                ecotype VARCHAR(200),
                location VARCHAR(200),
                growth_condition VARCHAR(200),
                other VARCHAR(400),
                processed BLOB
            )""",
        "indexes": {
            "ix_expressioninfo_species": "species",
            "ix_expressioninfo_array": "array",
            "ix_expressioninfo_experiment": "experiment",
            "ix_expressioninfo_sample": "sample",
            "ix_expressioninfo_tissue": "tissue",
            "ix_expressioninfo_ecotype": "ecotype",
            "ix_expressioninfo_location": "location",
            "ix_expressioninfo_growth_condition": "growth_condition",
        },
    },
    "expression": {
        "create": """
            CREATE TABLE IF NOT EXISTS expression (
                id INTEGER PRIMARY KEY,
                species INTEGER,
                accession VARCHAR(12),
                exp FLOAT,
                sample VARCHAR(12)
            )""",
        # Expression.accession / expression_values filter on species plus
        # accession or sample, so composite indexes serve them best.
        "indexes": {
            "ix_expression_species_accession": "species, accession, sample",
            # also carries accession and exp so sample/group queries need no table lookups
            "ix_expression_sample_cov": "species, sample, accession, exp",
        },
    },
}

CREATE_RE = re.compile(r"^CREATE TABLE `([^`]+)` \(")
COLUMN_RE = re.compile(r"^\s+`([^`]+)` ")
INSERT_RE = re.compile(rb"^INSERT INTO `([^`]+)` VALUES ")
# One value: a quoted string (with backslash escapes), or a bare token
# (number / NULL) up to the next separator.
VALUE_RE = re.compile(rb"'((?:[^'\\]|\\.)*)'|([^,()']+)", re.S)

MYSQL_ESCAPES = {
    b"0": "\0", b"b": "\b", b"n": "\n", b"r": "\r", b"t": "\t",
    b"Z": "\x1a", b"\\": "\\", b"'": "'", b'"': '"',
}
ESCAPE_RE = re.compile(rb"\\(.)", re.S)


def unescape(raw):
    if b"\\" not in raw:
        return raw.decode("utf-8")
    parts, last = [], 0
    for m in ESCAPE_RE.finditer(raw):
        parts.append(raw[last:m.start()].decode("utf-8"))
        ch = m.group(1)
        parts.append(MYSQL_ESCAPES.get(ch, ch.decode("utf-8")))
        last = m.end()
    parts.append(raw[last:].decode("utf-8"))
    return "".join(parts)


def bare(token):
    token = token.strip()
    if token == b"NULL":
        return None
    try:
        return int(token)
    except ValueError:
        return float(token)


def parse_rows(line, start):
    """Yield tuples from the `(...),(...);` part of an INSERT line."""
    pos, n = start, len(line)
    while pos < n:
        if line[pos:pos + 1] != b"(":
            # ',' between rows, or ';' / newline at the end
            pos += 1
            continue
        pos += 1
        row = []
        while True:
            m = VALUE_RE.match(line, pos)
            if m is None:
                raise ValueError("cannot parse value at byte %d" % pos)
            if m.group(1) is not None:
                row.append(unescape(m.group(1)))
            else:
                row.append(bare(m.group(2)))
            pos = m.end()
            sep = line[pos:pos + 1]
            pos += 1
            if sep == b")":
                break
            if sep != b",":
                raise ValueError("unexpected %r at byte %d" % (sep, pos - 1))
        yield tuple(row)


def default_db_path():
    url = os.environ.get("DATABASE_URL", "")
    if url.startswith("sqlite:///"):
        return url[len("sqlite:///"):]
    return os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app.db")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("dump", help="mysqldump .sql file")
    ap.add_argument("--db", default=default_db_path(),
                    help="SQLite file (default: DATABASE_URL or ./app.db)")
    ap.add_argument("--tables", nargs="+", choices=sorted(SCHEMA), default=sorted(SCHEMA),
                    help="tables to import (default: both)")
    ap.add_argument("--replace", action="store_true",
                    help="delete existing rows in the target tables first")
    ap.add_argument("--batch", type=int, default=50000,
                    help="rows per insert batch for lines that need Python parsing")
    args = ap.parse_args()

    con = sqlite3.connect(args.db)
    con.execute("PRAGMA journal_mode=OFF")
    con.execute("PRAGMA synchronous=OFF")
    con.execute("PRAGMA cache_size=-512000")  # ~500 MB page cache

    for table in args.tables:
        con.execute(SCHEMA[table]["create"])
        count = con.execute("SELECT COUNT(*) FROM %s" % table).fetchone()[0]
        if count and not args.replace:
            sys.exit("%s already has %d rows in %s; use --replace to overwrite"
                     % (table, count, args.db))
        if count:
            con.execute("DELETE FROM %s" % table)
        for name in SCHEMA[table]["indexes"]:
            con.execute("DROP INDEX IF EXISTS %s" % name)
    con.commit()

    wanted = {t.encode() for t in args.tables}
    columns = {}          # table -> column names as declared in the dump
    current = None
    totals = {t: 0 for t in args.tables}
    t0 = time.time()

    with open(args.dump, "rb") as f:
        for line in f:
            # Collect each table's column list from its CREATE TABLE block, so
            # rows land in the right SQLite columns whatever the dump's order.
            if line.startswith(b"CREATE TABLE"):
                current = CREATE_RE.match(line.decode()).group(1)
                columns[current] = []
                continue
            if current is not None:
                m = COLUMN_RE.match(line.decode("utf-8", "replace"))
                if m:
                    columns[current].append(m.group(1))
                elif line.startswith(b")"):
                    current = None
                continue

            m = INSERT_RE.match(line)
            if not m or m.group(1) not in wanted:
                continue
            table = m.group(1).decode()
            cols = columns[table]
            collist = ", ".join('"%s"' % c for c in cols)

            if b"\\" not in line:
                # Without backslash escapes the VALUES list is valid SQLite
                # as-is, and letting SQLite parse it is ~3x faster than Python.
                before = con.total_changes
                values = line[m.end():].rstrip().rstrip(b";").decode("utf-8")
                con.execute("INSERT INTO %s (%s) VALUES %s" % (table, collist, values))
                totals[table] += con.total_changes - before
                con.commit()
                print("\r%s: %s rows (%.0fs)" % (table, format(totals[table], ","),
                                                 time.time() - t0), end="", flush=True)
                continue

            sql = "INSERT INTO %s (%s) VALUES (%s)" % (table, collist, ", ".join("?" * len(cols)))
            batch = []
            for row in parse_rows(line, m.end()):
                if len(row) != len(cols):
                    raise ValueError("%s: row has %d values, expected %d: %r"
                                     % (table, len(row), len(cols), row[:3]))
                batch.append(row)
                if len(batch) >= args.batch:
                    con.executemany(sql, batch)
                    totals[table] += len(batch)
                    batch = []
            if batch:
                con.executemany(sql, batch)
                totals[table] += len(batch)
            con.commit()
            print("\r%s: %s rows (%.0fs)" % (table, format(totals[table], ","), time.time() - t0),
                  end="", flush=True)
    print()

    if "expression" in args.tables:
        # Some old sample/accession ids carry a stray double quote from the
        # original CSV load ('"SRR999607', 'SRR999607"'); strip it so those
        # rows match the rest of their sample.
        cleaned = 0
        for col in ("sample", "accession"):
            cur = con.execute("UPDATE expression SET %s = trim(%s, '\"') WHERE %s LIKE '%%\"%%'"
                              % (col, col, col))
            cleaned += cur.rowcount
        con.commit()
        print("stripped stray quotes from %s expression rows" % format(cleaned, ","))

    for table in args.tables:
        for name, cols in SCHEMA[table]["indexes"].items():
            print("building %s ..." % name, flush=True)
            con.execute("CREATE INDEX %s ON %s (%s)" % (name, table, cols))
        con.commit()
    con.execute("ANALYZE")
    con.commit()
    con.close()

    for table, n in totals.items():
        print("%-15s %s rows" % (table, format(n, ",")))
    print("done in %.0fs -> %s" % (time.time() - t0, args.db))


if __name__ == "__main__":
    main()
