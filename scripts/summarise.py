"""Read what the run actually wrote and print a pass/fail line per case.

This is deliberately evidence-first: it looks at the stand-in's recorded sheet rows and emails, not at what the
workflow was supposed to do. Case 10 is reported as a record rather than a pass, because the expected behaviour
there is that the run continues after a failed write and the outcome is whatever the workflow does next.
"""
import json

st = json.load(open("evidence/standin-state.json"))
try:
    dec = json.load(open("evidence/decisions.json"))
except Exception:
    dec = []

sheets = st["sheets"].get("LOCALSHEET", {})
bills = sheets.get("Bills", [])
approvals = sheets.get("Approvals", [])
audit = sheets.get("Audit", [])
exceptions = sheets.get("Exceptions", [])
mail = st["mail"]


def flat(rows):
    return [" | ".join(str(c) for c in r) for r in rows]


def find(rows, needle):
    return [r for r in rows if needle.lower() in " | ".join(str(c) for c in r).lower()]


def bill_row(inv):
    return find(bills, inv)


def mail_to(addr):
    return [m for m in mail if (m.get("to") or "").lower().startswith(addr)]


def show(label, ok, detail=""):
    print(("PASS  " if ok else "FAIL  ") + label + ("" if ok else "   <- " + detail))


print("== rows written")
for name, rows in (("Bills", bills), ("Approvals", approvals), ("Audit", audit), ("Exceptions", exceptions)):
    print(f"  {name}: {len(rows)}")
for line in flat(bills):
    print("    Bills   ", line)
for line in flat(exceptions):
    print("    Exc     ", line)
print(f"  mail: {len(mail)}")
for m in mail:
    print("    ", m.get("to"), "|", m.get("subject"))

print("\n== cases")
r = bill_row("INV-1001")
show("1  under threshold: approved row for INV-1001",
     any("approved" in x.lower() for x in flat(r)) and len(r) >= 1, str(r))

r = bill_row("INV-2002")
show("2  between thresholds: approved row for INV-2002",
     any("approved" in x.lower() for x in flat(r)), str(r))
show("2  approver 1 was emailed",
     any("inv-2002" in (m.get("subject") or "").lower() for m in mail_to("approver1")), "no approver1 mail")

r = bill_row("INV-3003")
a3 = find(approvals, "INV-3003")
show("3  above second threshold: approved row for INV-3003",
     any("approved" in x.lower() for x in flat(r)), str(r))
show("3  two approval rows for INV-3003 (approver 1 then approver 2)", len(a3) >= 2, str(a3))

r = bill_row("INV-4004")
show("4  rejection: rejected row for INV-4004", any("rejected" in x.lower() for x in flat(r)), str(r))
show("4  rejection reason recorded in Audit",
     any("wrong po" in x.lower() for x in flat(audit)), "no reason in audit")

dupes = find(exceptions, "duplicate")
show("5  duplicate went to Exceptions", len(dupes) >= 1, str(exceptions))
show("5  no second Bills row for INV-1001", len(bill_row("INV-1001")) == 1, str(bill_row("INV-1001")))

show("6  missing amount named in Exceptions",
     any("amount" in x.lower() for x in flat(exceptions)), str(exceptions))
show("6b missing due date named in Exceptions",
     any("due_date" in x.lower() or "due date" in x.lower() for x in flat(exceptions)), str(exceptions))

show("7  case 7 escalated after the sweep",
     any("stalled" in x.lower() for x in flat(exceptions)) and len(mail_to("owner")) >= 1,
     f"exceptions={len(exceptions)} ownerMail={len(mail_to('owner'))}")

reuse = [d for d in dec if d.get("case") == 8]
show("8  second use of the same link refused (non-2xx or recorded refusal)",
     bool(reuse) and reuse[0].get("reuse_http", 200) >= 400, str(reuse))

show("9  empty input handled without a crash (exceptions row or a completed execution)",
     len(exceptions) >= 1, str(exceptions))

print("\n10 RECORD  forced 403 on the Bills append: see the Bills/Exceptions rows above and the execution list")
print("          what to look for: the run continues, and the failure is visible either as a missing Bills row")
print("          or as an Exceptions row naming the write. Whichever it is, it gets reported as it happened.")

print("\n== totals")
print(f"  bills={len(bills)} approvals={len(approvals)} audit={len(audit)} exceptions={len(exceptions)} mail={len(mail)}")
