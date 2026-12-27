#!/usr/bin/env bash
# Start n8n, create the owner, import the local-run variant of the workflow and activate it.
set -euo pipefail

BASE=http://127.0.0.1:5678
JAR=evidence/cookies.txt
export N8N_USER_FOLDER="$PWD/.n8n"
export N8N_PORT=5678
export N8N_HOST=127.0.0.1
export N8N_SECURE_COOKIE=false
export N8N_DIAGNOSTICS_ENABLED=false
export N8N_VERSION_NOTIFICATIONS_ENABLED=false
export N8N_TEMPLATES_ENABLED=false
export N8N_PERSONALIZATION_ENABLED=false
export N8N_LOG_LEVEL=warn
export N8N_ENFORCE_SETTINGS_FILE_PERMISSIONS=false
export N8N_RUNNERS_ENABLED=false

echo "== starting n8n"
mkdir -p evidence
nohup n8n start > evidence/n8n.log 2>&1 &
echo "pid $!"

for i in $(seq 1 60); do
  if curl -s --max-time 2 "$BASE/rest/settings" | head -c 20 | grep -q '{"data"'; then
    echo "n8n up after ~$((i * 2))s"
    break
  fi
  sleep 2
done
curl -s --max-time 5 "$BASE/rest/settings" | head -c 120; echo

echo "== owner setup"
curl -s -c "$JAR" -b "$JAR" -X POST "$BASE/rest/owner/setup" \
  -H 'Content-Type: application/json' -H 'browser-id: cicd' \
  -d '{"email":"owner@test.local","firstName":"Test","lastName":"Owner","password":"LocalTest12345","agree":true}' \
  | head -c 200; echo

echo "== who am I"
curl -s -b "$JAR" "$BASE/rest/login" | head -c 160; echo

echo "== building the run variant"
python3 scripts/make_local_variant.py

echo "== importing"
python3 - <<'PY' > /tmp/wfpayload.json
import json
wf = json.load(open("workflow-local.json"))
out = {k: wf[k] for k in ("name", "nodes", "connections") if k in wf}
out["settings"] = wf.get("settings", {"executionOrder": "v1"})
print(json.dumps(out))
PY
IMPORT=$(curl -s -b "$JAR" -c "$JAR" -X POST "$BASE/rest/workflows" \
  -H 'Content-Type: application/json' -H 'browser-id: cicd' --data-binary @/tmp/wfpayload.json)
echo "$IMPORT" | head -c 300; echo
ID=$(echo "$IMPORT" | python3 -c "import sys,json;print(json.load(sys.stdin).get('data',{}).get('id',''))")
if [ -z "$ID" ]; then echo "import failed"; exit 1; fi
echo "workflow id: $ID"
echo "$ID" > evidence/workflow-id.txt

echo "== activating"
curl -s -b "$JAR" -X POST "$BASE/rest/workflows/$ID/activate" -H 'browser-id: cicd' | head -c 200; echo

echo "== confirming it is active"
for i in $(seq 1 20); do
  ACTIVE=$(curl -s -b "$JAR" "$BASE/rest/workflows/$ID" | python3 -c "import sys,json;print(json.load(sys.stdin).get('data',{}).get('active'))" 2>/dev/null || echo "")
  if [ "$ACTIVE" = "True" ]; then echo "active"; break; fi
  sleep 2
done
echo "active: ${ACTIVE:-unknown}"
# give the webhook registry a moment; a probe POST would pollute the run, so this is a plain wait
sleep 5
