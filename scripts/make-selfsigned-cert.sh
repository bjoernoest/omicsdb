#!/bin/sh
# Create a self-signed certificate in ./certs for DOMAIN (a host name or an IP address).
# Use it until you have a real domain; then switch to Let's Encrypt (see DEPLOY.md).
set -e
cd "$(dirname "$0")/.."
DOMAIN="${1:-$(grep -E '^DOMAIN=' .env | cut -d= -f2)}"
[ -n "$DOMAIN" ] || { echo "usage: $0 <domain-or-ip>"; exit 1; }
case "$DOMAIN" in
  *[!0-9.]*) SAN="DNS:$DOMAIN" ;;
  *)         SAN="IP:$DOMAIN" ;;
esac
mkdir -p certs
openssl req -x509 -nodes -newkey rsa:2048 -days 365 \
  -keyout certs/privkey.pem -out certs/fullchain.pem \
  -subj "/CN=$DOMAIN" -addext "subjectAltName=$SAN"
chmod 600 certs/privkey.pem
echo "Self-signed certificate for $DOMAIN written to ./certs (browsers will warn)."
