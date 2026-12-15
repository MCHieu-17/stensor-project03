#!/usr/bin/env bash
# Dựng mock API + next dev trên BẢN SAO (apps/_web_tmp) để không đụng .next của bạn, rồi chụp ảnh.
# Dùng:  e2e/run.sh [tên-lọc] [--out=thư-mục]      (chỉ dừng các tiến trình do chính script này mở)
set -u
HERE="$(cd "$(dirname "$0")" && pwd)"; WEB="$(dirname "$HERE")"; APPS="$(dirname "$WEB")"; TMP="$APPS/_web_tmp"
rm -rf "$TMP" && mkdir -p "$TMP"
( cd "$WEB" && tar --exclude=node_modules --exclude=.next --exclude=e2e/out --exclude=e2e/baseline -cf - . ) | ( cd "$TMP" && tar -xf - )
node "$WEB/e2e/mock/server.mjs" >/tmp/ui-mock.log 2>&1 & MOCK=$!
( cd "$TMP" && exec env BACKEND_URL=http://127.0.0.1:8765 NEXT_TELEMETRY_DISABLED=1 ../../node_modules/.bin/next dev -p 3100 >/tmp/ui-dev.log 2>&1 ) & DEV=$!
cleanup() { kill "$MOCK" 2>/dev/null; kill "$DEV" 2>/dev/null; sleep 1; rm -rf "$TMP"; }
trap cleanup EXIT
for i in $(seq 1 60); do curl -s -o /dev/null http://localhost:3100/login && break; sleep 1; done
curl -s -o /dev/null http://localhost:3100/ ; curl -s -o /dev/null http://localhost:3100/voices; curl -s -o /dev/null http://localhost:3100/formats; curl -s -o /dev/null http://localhost:3100/p/p-plan
node "$WEB/e2e/shots.mjs" "$@"
