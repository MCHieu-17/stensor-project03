#!/usr/bin/env bash
# Typecheck (và build nếu có --build) trên BẢN SAO sạch, không đụng .next của bạn.
set -eu
HERE="$(cd "$(dirname "$0")" && pwd)"; WEB="$(dirname "$HERE")"; APPS="$(dirname "$WEB")"; TMP="$APPS/_web_tmp"
rm -rf "$TMP" && mkdir -p "$TMP"
trap 'rm -rf "$TMP"' EXIT
( cd "$WEB" && tar --exclude=node_modules --exclude=.next --exclude=e2e/out --exclude=e2e/baseline -cf - . ) | ( cd "$TMP" && tar -xf - )
cd "$TMP"
../../node_modules/.bin/tsc --noEmit && echo "tsc OK"
if [ "${1:-}" = "--build" ]; then NEXT_TELEMETRY_DISABLED=1 BACKEND_URL=http://127.0.0.1:8765 ../../node_modules/.bin/next build 2>&1 | tail -25; fi
