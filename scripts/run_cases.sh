#!/usr/bin/env bash
# Fire the ten cases at the running n8n and record what happened.
# Every request the workflow makes lands on the local stand-in, which keeps the sheet state and every email.
set -uo pipefail

BASE=http://127.0.0.1:5678
JAR=evidence/cookies.txt
STANDIN=http://127.0.0.1:9999
OUT=evidence
mkdir -p "$OUT"

post() { # name, json
  local name="$1" payload="$2"
  echo "== $name"
  local code
  code=$(curl -s -o "$OUT/$name.response" -w '%{http_code}' -X POST "$BASE/webhook/vendor-bill" \
    -H 'Content-Type: application/json' --data-binary "$payload")
  echo "   http $code"
  sleep 3
}

echo "### reset the stand-in"
curl -s -X POST "$STANDIN/_reset" -H 'Content-Type: application/json' -d '{}' > /dev/null

post case01 '{"vendor":"Northwind Ltd","invoice_no":"INV-1001","amount":240,"currency":"USD","due_date":"2027-01-15","requester_email":"requester@test.local","attachment_name":"inv-1001.pdf"}'
post case02 '{"vendor":"Contoso Freight","invoice_no":"INV-2002","amount":1240.50,"currency":"USD","due_date":"2027-01-20","requester_email":"requester@test.local","attachment_name":"inv-2002.pdf"}'
post case03 '{"vendor":"Fabrikam Supply","invoice_no":"INV-3003","amount":9000,"currency":"USD","due_date":"2027-02-01","requester_email":"requester@test.local","attachment_name":"inv-3003.pdf"}'
post case04 '{"vendor":"Contoso Freight","invoice_no":"INV-4004","amount":1240.50,"currency":"USD","due_date":"2027-01-20","requester_email":"requester@test.local","attachment_name":"inv-4004.pdf"}'
post case05 '{"vendor":"Northwind Ltd","invoice_no":"INV-1001","amount":240,"currency":"USD","due_date":"2027-01-15","requester_email":"requester@test.local","attachment_name":"inv-1001.pdf"}'
post case06 '{"vendor":"Adatum Parts","invoice_no":"INV-6006","currency":"USD","due_date":"2027-01-25","requester_email":"requester@test.local"}'
post case06b '{"vendor":"Adatum Parts","invoice_no":"INV-6007","amount":300,"currency":"USD","requester_email":"requester@test.local"}'
post case07 '{"vendor":"Proseware Labs","invoice_no":"INV-7007","amount":1240.50,"currency":"USD","due_date":"2027-02-10","requester_email":"requester@test.local","attachment_name":"inv-7007.pdf"}'
post case09 '{}'

echo "### decisions taken from the Approvals rows the run itself wrote"
python3 scripts/decisions.py > "$OUT/decisions.sh"
cat "$OUT/decisions.sh"
bash "$OUT/decisions.sh"

echo "### waiting for the one-minute sweep to escalate case 7"
sleep 75

echo "### case 10: force a 403 on the Bills append"
curl -s -X POST "$STANDIN/_fail" -H 'Content-Type: application/json' -d '{"key":"LOCALSHEET/Bills"}' > /dev/null
post case10 '{"vendor":"Trey Research","invoice_no":"INV-1010","amount":120,"currency":"USD","due_date":"2027-03-01","requester_email":"requester@test.local","attachment_name":"inv-1010.pdf"}'
curl -s -X POST "$STANDIN/_reset" -H 'Content-Type: application/json' -d '{}' > /dev/null

echo "### executions"
curl -s -b "$JAR" "$BASE/rest/executions?limit=50" > "$OUT/executions.json"
python3 - <<'PY'
import json
d = json.load(open('evidence/executions.json'))
rows = d.get('data', {}).get('results', d.get('data', []))
print('executions:', len(rows))
for r in rows[:40]:
    print(' ', r.get('id'), r.get('status'), r.get('mode'), r.get('startedAt'))
PY

echo "### stand-in state"
curl -s "$STANDIN/_state" > "$OUT/standin-state.json"
python3 - <<'PY'
import json
st = json.load(open('evidence/standin-state.json'))
for tab, rows in st['sheets'].get('LOCALSHEET', {}).items():
    print(f'== {tab}: {len(rows)} rows')
    for r in rows:
        print('   ', r)
print('== mail:', len(st['mail']))
for m in st['mail']:
    print('   ', m.get('to'), '|', m.get('subject'))
PY
