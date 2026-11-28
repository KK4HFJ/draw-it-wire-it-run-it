#!/bin/sh
# make-certs.sh NAME [NAME or IP ...]
# A private certificate authority (CA) and a server certificate for Mosquitto, so the
# ESP32s and the panel can use MQTT over TLS on port 8883 and check they're talking to
# YOUR broker. Give every name and address the boards and panels will use to reach it:
#
#   ./make-certs.sh pi-a.local 192.168.1.10 100.101.102.103
#
# Writes into ./certs (or $CERT_DIR):
#   ca.crt       public: copy it to each board's secrets.h and the panel's caFile
#   ca.key       SECRET: it can make certificates your boards will trust. Keep it off the
#                broker if you can, and never put it in git, a message or a sketch.
#   server.crt   public: Mosquitto's certificate
#   server.key   secret: Mosquitto's private key (readable by the mosquitto user only)
# Run it again with new names to re-issue server.crt; the CA is kept, so boards need
# no change. Delete ca.key and ca.crt only if you want to start again from scratch.
# Keys are ECDSA P-256: an ESP32 finishes the TLS handshake faster than with RSA.
set -e
[ $# -ge 1 ] || { echo "usage: $0 NAME [NAME or IP ...]" >&2; exit 2; }
OUT=${CERT_DIR:-certs}
mkdir -p "$OUT"
cd "$OUT"
umask 077

if [ ! -f ca.key ]; then
  openssl req -x509 -newkey ec -pkeyopt ec_paramgen_curve:prime256v1 -nodes -days 3650 -subj "/CN=Home MQTT CA" \
    -keyout ca.key -out ca.crt 2>/dev/null
  echo "new CA: ca.crt (public), ca.key (keep it secret)"
fi

SAN=""
for n in "$@"; do
  case "$n" in
    *[!0-9.]*) SAN="$SAN,DNS:$n" ;;    # a name
    *)         SAN="$SAN,IP:$n" ;;     # an IPv4 address
  esac
done
printf 'subjectAltName=%s\nextendedKeyUsage=serverAuth\n' "${SAN#,}" > server.ext

openssl req -newkey ec -pkeyopt ec_paramgen_curve:prime256v1 -nodes -subj "/CN=$1" -keyout server.key -out server.csr 2>/dev/null
openssl x509 -req -in server.csr -CA ca.crt -CAkey ca.key -CAcreateserial -days 825 \
  -extfile server.ext -out server.crt 2>/dev/null
rm -f server.csr server.ext
chmod 644 ca.crt server.crt
echo "server.crt for: ${SAN#,}"
