#!/usr/bin/env bash
# Kiểm tra .env có đủ secret bắt buộc chưa. Chỉ in TÊN biến còn thiếu, không bao giờ in giá trị.
set -euo pipefail
file="${1:-.env}"
[[ -f "$file" ]] || { echo "Chưa có $file — chạy: cp .env.example .env"; exit 1; }

missing=0
check() {  # name, min length
  local value
  value="$(grep -E "^$1=" "$file" | tail -n1 | cut -d= -f2- | sed -E 's/[[:space:]]+#.*$//; s/^["'\'']|["'\'']$//g')" || true
  if [[ -z "$value" || "$value" == change-me || "$value" == dev-internal-token || ${#value} -lt $2 ]]; then
    echo "  thiếu hoặc còn giá trị mẫu: $1"
    missing=1
  fi
}
check DJANGO_SECRET_KEY 32
for name in PLANNER_TOKEN PRODUCER_TOKEN RENDERER_TOKEN TTS_TOKEN; do check "$name" 24; done

if (( missing )); then
  echo "→ chạy scripts/gen-secrets.sh rồi dán các dòng đó vào $file"
  exit 1
fi
echo ".env đủ secret bắt buộc."
