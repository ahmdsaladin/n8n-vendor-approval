"""Take the decisions for the cases that need one, using the Approvals rows the workflow wrote.

Token rule from the workflow: base64url(bill_id + ':' + asked_at), padding stripped.
Case 7 is deliberately left unanswered so the sweep can escalate it.
"""
import base64
import json
import time
import urllib.parse
import urllib.request

BASE = "http://127.0.0.1:5678"
STANDIN = "http://127.0.0.1:9999"

DECIDE = {
    "INV-2002": ("approved", "approver1@test.local", ""),
    "INV-3003": ("approved", "approver1@test.local", ""),
    "INV-4004": ("rejected", "approver1@test.local", "Wrong PO, resubmit against PO-88"),
}
SECOND = {"INV-3003": ("approved", "approver2@test.local", "")}

log = []


def state():
    return json.load(urllib.request.urlopen(STANDIN + "/_state"))


def token(bill_id, asked_at):
    return base64.urlsafe_b64encode(f"{bill_id}:{asked_at}".encode()).decode().rstrip("=")


def decide(bill_id, asked_at, decision, who, reason):
    q = {"bill": bill_id, "decision": decision, "token": token(bill_id, asked_at), "by": who}
    if reason:
        q["reason"] = reason
    url = BASE + "/webhook/vendor-bill-decision?" + urllib.parse.urlencode(q)
    req = urllib.request.Request(url, method="POST", data=b"")
    try:
        with urllib.request.urlopen(req) as r:
            code = r.status
    except urllib.error.HTTPError as e:
        code = e.code
    log.append({"bill": bill_id, "decision": decision, "by": who, "http": code})
    print(f"  {decision:8} {bill_id:32} by {who:20} -> {code}")
    time.sleep(2)
    return code


def rows_with_status(want="waiting"):
    st = state()
    return [r for r in st["sheets"].get("LOCALSHEET", {}).get("Approvals", [])
            if len(r) > 6 and str(r[6]).strip().lower() == want]


print("== round 1: approver 1")
for row in rows_with_status():
    bill, level, asked_at = row[0], row[1], row[2]
    if "1" not in str(level):
        continue
    for inv, (decision, who, reason) in DECIDE.items():
        if inv.lower().replace("inv-", "") in bill.lower() or inv.lower() in bill.lower():
            code = decide(bill, asked_at, decision, who, reason)
            if inv == "INV-2002":
                # case 8: the same link a second time must be refused
                print("  case 8: reusing the INV-2002 link")
                again = decide(bill, asked_at, decision, who, reason)
                log.append({"case": 8, "reuse_http": again})
            break

print("== round 2: approver 2")
time.sleep(3)
for row in rows_with_status():
    bill, level, asked_at = row[0], row[1], row[2]
    if "2" not in str(level):
        continue
    for inv, (decision, who, reason) in SECOND.items():
        if inv.lower() in bill.lower():
            decide(bill, asked_at, decision, who, reason)
            break

json.dump(log, open("evidence/decisions.json", "w"), indent=1)
print("== decisions written to evidence/decisions.json")
