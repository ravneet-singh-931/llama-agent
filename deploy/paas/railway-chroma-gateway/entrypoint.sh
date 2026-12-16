#!/bin/sh
set -eu

: "${CHROMA_GATEWAY_TOKEN:?CHROMA_GATEWAY_TOKEN is required}"
: "${CHROMA_UPSTREAM_HOST:?CHROMA_UPSTREAM_HOST is required}"
CHROMA_UPSTREAM_PORT="${CHROMA_UPSTREAM_PORT:-8000}"

# These values are substituted into an Nginx config, so constrain them to
# characters that cannot change its syntax. The documented token generator
# produces exactly 64 hexadecimal characters.
case "$CHROMA_GATEWAY_TOKEN" in
    ''|*[!0123456789abcdefABCDEF]*)
        echo "CHROMA_GATEWAY_TOKEN must be a 64-character hexadecimal token" >&2
        exit 1
        ;;
esac
if [ "${#CHROMA_GATEWAY_TOKEN}" -ne 64 ]; then
    echo "CHROMA_GATEWAY_TOKEN must be exactly 64 hexadecimal characters" >&2
    exit 1
fi

case "$CHROMA_UPSTREAM_HOST" in
    ''|*[!A-Za-z0-9.-]*)
        echo "CHROMA_UPSTREAM_HOST must be a Railway private hostname" >&2
        exit 1
        ;;
esac
case "$CHROMA_UPSTREAM_PORT" in
    ''|*[!0-9]*)
        echo "CHROMA_UPSTREAM_PORT must be numeric" >&2
        exit 1
        ;;
esac

umask 077
sed \
    -e "s|__CHROMA_GATEWAY_TOKEN__|${CHROMA_GATEWAY_TOKEN}|g" \
    -e "s|__CHROMA_UPSTREAM_HOST__|${CHROMA_UPSTREAM_HOST}|g" \
    -e "s|__CHROMA_UPSTREAM_PORT__|${CHROMA_UPSTREAM_PORT}|g" \
    /etc/nginx/nginx.conf.template > /etc/nginx/nginx.conf

nginx -t
exec nginx -g 'daemon off;'
