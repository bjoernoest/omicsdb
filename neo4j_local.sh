#!/bin/sh
# Start/stop the user-space Neo4j installed in ~/neo4j-local (no root or Docker needed).
# Usage: ./neo4j_local.sh start|stop|status|shell
set -e
DIR="${NEO4J_LOCAL_DIR:-$HOME/neo4j-local}"
export JAVA_HOME="$DIR/jre" PATH="$DIR/jre/bin:$PATH"
HOME_N=$(ls -d "$DIR"/neo4j-community-* | head -1)
case "$1" in
  shell) . "$(dirname "$0")/.env"; exec "$HOME_N/bin/cypher-shell" -u "$NEO4J_USER" -p "$NEO4J_PASSWORD" ;;
  start|stop|status) exec "$HOME_N/bin/neo4j" "$1" ;;
  *) echo "usage: $0 start|stop|status|shell"; exit 1 ;;
esac
