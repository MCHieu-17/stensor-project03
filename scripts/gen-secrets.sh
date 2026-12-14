#!/usr/bin/env bash
# In ra secret ngẫu nhiên cho .env (mỗi service một token). Script KHÔNG đọc hay ghi .env:
# tự dán các dòng này vào .env, thay cho dòng cùng tên đang có.
#
#   scripts/gen-secrets.sh
set -euo pipefail

gen() { python3 -c 'import secrets; print(secrets.token_urlsafe(36))'; }

echo "DJANGO_SECRET_KEY=$(gen)$(gen)"
for name in PLANNER_TOKEN PRODUCER_TOKEN RENDERER_TOKEN TTS_TOKEN; do
  echo "${name}=$(gen)"
done
