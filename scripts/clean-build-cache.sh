#!/usr/bin/env bash
# Xoá cache build Docker (BuildKit) để lấy lại ổ cứng. Không xoá image, container hay volume.
# Cache là dùng chung toàn máy: các project Docker khác sẽ build lần sau chậm hơn một lần.
#
#   scripts/clean-build-cache.sh           xoá cache không dùng trong 24h qua
#   scripts/clean-build-cache.sh --all     xoá toàn bộ cache build
set -euo pipefail

echo "Trước khi dọn:"
docker system df | sed -n '1p;/Build Cache/p'

if [[ "${1:-}" == "--all" ]]; then
  docker builder prune --all --force
else
  docker builder prune --force --filter "until=24h"
fi

echo "Sau khi dọn:"
docker system df | sed -n '1p;/Build Cache/p'
