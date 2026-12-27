"""Build the run variant of the shipping workflow.

Same nodes and same logic as vendor-approval.json. Three documented changes, and nothing else:
  1. the two Google hosts are pointed at the local stand-in (127.0.0.1:9999)
  2. the predefined OAuth credential requirement is removed (there is no Google account on a runner)
  3. the Config node is filled, and the hourly sweep is set to every minute so case 7 can fire inside the run
"""
import json

SRC = "vendor-approval.json"
OUT = "workflow-local.json"

CFG = {
    "AUTO_APPROVE_UNDER": 500,
    "SECOND_APPROVER_OVER": 5000,
    "CURRENCY": "USD",
    "APPROVER_1_EMAIL": "approver1@test.local",
    "APPROVER_2_EMAIL": "approver2@test.local",
    "ESCALATION_EMAIL": "owner@test.local",
    "ESCALATE_AFTER_HOURS": 0,
    "LEDGER_SHEET_ID": "LOCALSHEET",
    "EXCEPTIONS_SHEET_ID": "LOCALSHEET",
    "PUBLIC_BASE_URL": "http://127.0.0.1:5678",
}

wf = json.load(open(SRC))
subs = {"sheets_host": 0, "gmail_host": 0, "auth_removed": 0, "sweep_every_minute": 0}

for n in wf["nodes"]:
    p = n["parameters"]
    for k, v in list(p.items()):
        if isinstance(v, str):
            if "https://sheets.googleapis.com" in v:
                p[k] = v.replace("https://sheets.googleapis.com", "http://127.0.0.1:9999")
                subs["sheets_host"] += 1
            if "https://gmail.googleapis.com" in v:
                p[k] = v.replace("https://gmail.googleapis.com", "http://127.0.0.1:9999")
                subs["gmail_host"] += 1
    if n["type"] == "n8n-nodes-base.httpRequest":
        p.pop("authentication", None)
        p.pop("nodeCredentialType", None)
        if n.pop("credentials", None) is not None:
            subs["auth_removed"] += 1
    if n["name"] == "Config":
        for a in n["parameters"]["assignments"]["assignments"]:
            if a["name"] in CFG:
                a["value"] = CFG[a["name"]]
                a["type"] = "number" if isinstance(CFG[a["name"]], int) else "string"
    if n["name"] == "Hourly sweep":
        n["parameters"]["rule"] = {"interval": [{"field": "minutes", "minutesInterval": 1}]}
        subs["sweep_every_minute"] += 1

wf["name"] = "Vendor bill approval chain (ten-case run)"
json.dump(wf, open(OUT, "w"), indent=1)
print(json.dumps({"written": OUT, "nodes": len(wf["nodes"]), "substitutions": subs}, indent=1))
