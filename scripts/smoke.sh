#!/usr/bin/env bash
set -euo pipefail
base="${1:?Usage: bash scripts/smoke.sh https://test-api.example}"
base="${base%/}"
: "${SMOKE_EMAIL:?Set a test citizen email}" "${SMOKE_PASSWORD:?Set the test citizen password}"
export SMOKE_EMAIL SMOKE_PASSWORD
curl -fsS "$base/health"
printf '\n'
auth=$(python -c 'import json,os;print(json.dumps({"email":os.environ["SMOKE_EMAIL"],"password":os.environ["SMOKE_PASSWORD"]}))' | curl -fsS -H 'Content-Type: application/json' --data-binary @- "$base/api/auth/login")
token=$(python -c 'import json,sys;print(json.load(sys.stdin)["access_token"])' <<<"$auth")
printf 'Login OK\n'
created=$(curl -fsS -H "Authorization: Bearer $token" -H 'Content-Type: application/json' -d '{"title":"Smoke test road request","description":"Fictional road damage for deployment verification.","category":"Roads and potholes"}' "$base/api/complaints")
tracking=$(python -c 'import json,sys;print(json.load(sys.stdin)["tracking_id"])' <<<"$created")
curl -fsS -H "Authorization: Bearer $token" "$base/api/complaints?search=$tracking" | python -c 'import json,sys; rows=json.load(sys.stdin)["items"]; assert any(x["tracking_id"]==sys.argv[1] for x in rows);print("Created and listed",sys.argv[1])' "$tracking"
