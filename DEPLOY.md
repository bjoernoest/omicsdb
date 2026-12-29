# Deploying OmicsDB

Stack: **nginx** (HTTPS on 443; HTTP redirects to it) → **gunicorn/Flask** → **Neo4j 5.26**.
Neo4j is only reachable from the host (`127.0.0.1`), never from the internet.

## 1. Server
- Linux server with Docker and docker-compose, ports 80 and 443 open.
- RAM: at least 8 GB (Neo4j heap 2 GB + page cache 4 GB + web). The store is ~12 GB; more page cache = faster.
- Disk: ~30 GB free (store + images).
- A DNS `A` record for your domain pointing at the server (needed for the certificate).

## 2. Code and settings
```bash
git clone <repo> omicsdb && cd omicsdb
cp .env.example .env
```
Edit `.env`: set `SECRET_KEY` (e.g. `python3 -c "import secrets; print(secrets.token_hex(32))"`),
`DOMAIN`, `NEO4J_PASSWORD`, `NEO4J_DATA_DIR`, and `NEO4J_UID`/`NEO4J_GID` (the owner of that directory).

## 3. The Neo4j data
The store must be the **Neo4j 5.26** one (already migrated from 3.5). Stop the local Neo4j first
(`./neo4j_local.sh stop`), then copy its `data/` directory to the server:
```bash
tar -C ~/neo4j-local/neo4j-community-5.26.14/data -cf - . | ssh user@server 'mkdir -p /srv/omicsdb/neo4j && tar -C /srv/omicsdb/neo4j -xf -'
```
and set `NEO4J_DATA_DIR=/srv/omicsdb/neo4j` (and the matching `NEO4J_UID/GID`) in the server's `.env`.
The password in `NEO4J_PASSWORD` must be the one the store was created with (it lives in `dbms/` and `databases/system`).
Changing it later: `docker-compose exec neo4j cypher-shell -u neo4j -p <old> "ALTER CURRENT USER SET PASSWORD FROM '<old>' TO '<new>'"`, then update `.env`.

## 4. Optional data (read-only mounts)
- `SPECIES_DIR` (default `./data/species`): FASTA/GFF files for sequence downloads (`/api/<tax>/seqout/...`). Layout: `<tax_id>/<file>.fa.gz` with its `.fai` and `.gzi` index next to it. Inside the container it appears at `SPECIES_ROOT` (`/var/www/s3/species`); without Docker set `SPECIES_ROOT` to the folder directly.
  - If this is a mounted S3 bucket (s3fs, goofys, rclone), mount it with `allow_other` (and `user_allow_other` in `/etc/fuse.conf`) so Docker can read it, and mount it before `docker-compose up`.
  - Random reads over FUSE are slow: enable local caching (e.g. s3fs `-o use_cache=/var/cache/s3fs`), or keep the small `.fai`/`.gzi` and BLAST files on local disk.
  - Missing storage, files or indexes return a 404/503 JSON message instead of a server error.
  Without it those downloads answer "Something went wrong".
- `BLAST_DIR` (default `./data/blast`): protein BLAST databases named `<tax_id>.p*` (e.g. `3702.phr`). Without it BLAST answers "No BLAST database".
- Expression data lives in `DATABASE_URL` (default: an empty SQLite file in the `appdata` volume). The expression plots/heatmaps need it filled.

## 5. Run
```bash
docker-compose up -d --build
docker-compose ps                 # neo4j should become "healthy" (first start can take a minute)
docker-compose logs -f web
```
Before the first start create a certificate in `./certs` (nginx will not start without one):
`./scripts/make-selfsigned-cert.sh` (self-signed, browsers warn; fine for an IP address).

**Let's Encrypt (needs a domain with an A record to this server):**
`docker run --rm -v $PWD/certs-le:/etc/letsencrypt -v $PWD/acme:/var/www/acme certbot/certbot certonly --webroot -w /var/www/acme -d <DOMAIN> -m <you@example.org> --agree-tos`,
then copy `certs-le/live/<DOMAIN>/{fullchain,privkey}.pem` to `./certs/` and `docker compose restart nginx`. Renew with the same command every ~60 days.

Open `https://<DOMAIN>`. For a local try-out leave `DOMAIN=localhost` (use the self-signed certificate script; browsers will warn).

## 6. Operations
- Update: `git pull && docker-compose up -d --build`
- Backup (needs the DB stopped): `docker-compose stop neo4j web && docker-compose run --rm --no-deps -v "$PWD/backups:/backups" neo4j neo4j-admin database dump neo4j --to-path=/backups && docker-compose start neo4j web`
- Neo4j browser (admin): `ssh -L 7474:localhost:7474 -L 7687:localhost:7687 user@server`, then http://localhost:7474

## Security checklist
- This repository has a clean history; never commit `.env`.
- Keep `.env` out of git (it is ignored) and `chmod 600 .env`.
- Do not publish ports 7474/7687 (compose binds them to 127.0.0.1 on purpose).
