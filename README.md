# OmicsDB

A web viewer for multi-species omics data: species and gene pages, co-expression and
interaction networks, cross-species network alignment, GO enrichment, expression
plots and BLAST. Gene, network and annotation data live in a Neo4j graph database;
expression data is optional.

This repository is an archived, deployable copy of the code. It contains **no data**:
you need your own Neo4j store (see [DATA_SOURCES.md](DATA_SOURCES.md) for the origin and
terms of the public data sets it was built from).

## Quick start

Requires Python 3.12 and a running Neo4j 5 instance.

```bash
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env        # set SECRET_KEY and the NEO4J_* values
python run.py               # http://127.0.0.1:5001
```

`./neo4j_local.sh start` runs a user-space Neo4j without Docker.

## Deployment

`docker compose up -d --build` starts nginx (HTTPS on 443), the Flask app under
gunicorn, and Neo4j. Certificates, S3/FUSE-mounted sequence files and tuning are
described in [DEPLOY.md](DEPLOY.md).

Login, admin, upload and data-processing routes exist in the code but are **disabled**
unless `ENABLE_PLATFORM=1`. Several of them have no authentication of their own, so do
not enable them on a public server.

## Layout

| Path | Contents |
|---|---|
| `app/` | Flask application (blueprints: `data`, `api`, `tools`, `main`, plus `accounts`, `admin`, `userdata` for the platform features) |
| `app/models.py`, `app/neo4j_db.py` | Neo4j queries and models |
| `app/utils/` | Network generation, GO enrichment, sequence-file access |
| `app/templates/`, `app/static/` | Jinja templates, JS/CSS |
| `networks/` | Command-line tools to build and evaluate co-expression networks (see its README) |
| `scripts/` | Import and deployment helpers; `scripts/legacy/` holds old, unmaintained one-off scripts |
| `migrations/` | Alembic migrations for the optional SQL database |
| `nginx/`, `Dockerfile`, `docker-compose.yml` | Deployment |

## Tests

```bash
python -m pytest networks/tests
```

## Licence


Code: AGPL-3.0-or-later (see `LICENSE`); a commercial licence is available for use without the AGPL's
source-sharing obligations (see `COMMERCIAL-LICENSE.md`). The code is free to use; the data it works with is not covered by that licence, and you are responsible for the terms of the data you use (`DATA_SOURCES.md`).
