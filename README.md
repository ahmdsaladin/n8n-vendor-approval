# Vendor Bill Approval Chain - ten-case run

This repository exists to produce one thing: evidence that the workflow in `vendor-approval.json` actually runs
in a real n8n, on all ten of its branches, with the run's own log to show for it.

GitHub Actions gives what a small sandbox does not: enough memory to install n8n, and unattended minutes.

## What runs

`.github/workflows/ten-cases.yml`, started by hand from the Actions tab (or on a push to `scripts/`):

1. Installs n8n 2.50.18 on the runner.
2. Starts a local stand-in for the two Google APIs (`scripts/standin_server.py`). It implements the Sheets
   append/read endpoints and the Gmail send endpoint the workflow calls, records every request, and keeps the
   sheet state so later cases can read what earlier cases wrote. No Google account, credential or real sheet is
   touched.
3. Starts n8n, creates the local owner, imports the run variant of the workflow and activates it.
4. Fires the ten cases at the production webhook.
5. Reads the Approvals rows the workflow itself wrote, builds the decision links from them, and takes the
   decisions the cases need.
6. Uploads `evidence/` as an artifact: the bring-up log, the run log, the execution list, every recorded sheet
   row and every email, plus `summary.txt` with a PASS/FAIL line per case.

## The three changes the run variant makes

`scripts/make_local_variant.py` prints them on every run:

- the two Google hosts point at `127.0.0.1:9999` instead of `sheets.googleapis.com` and `gmail.googleapis.com`;
- the predefined OAuth credential requirement is removed, because there is no Google account on a runner;
- the Config node is filled with test values, and the hourly sweep runs every minute so case 7 can fire inside
  the job.

Nothing else about the workflow changes: same nodes, same connections, same code.

## The ten cases and what a pass looks like

| # | Case | Pass looks like |
|---|---|---|
| 1 | bill under the auto-approve threshold | a Bills row for INV-1001 with status approved, an Audit row, the requester emailed |
| 2 | between the thresholds | approver 1 emailed with approve/reject links; approving writes an approved Bills row |
| 3 | above the second threshold | approver 1 then approver 2 both asked; two Approvals rows; approved only after both |
| 4 | rejection with a reason | Bills row rejected, the reason recorded in Audit, the requester told |
| 5 | duplicate vendor + invoice number | an Exceptions row of kind duplicate, and no second Bills row for INV-1001 |
| 6 | missing amount, and missing due date | Exceptions rows naming `amount` and `due_date`, the run continuing |
| 7 | nobody answers inside the window | after the sweep: an escalation email to the escalation address and a stalled row |
| 8 | the same approval link used twice | the second use refused, a refusal recorded, the Bills row unchanged |
| 9 | empty input | handled without a crash, with the gap recorded |
| 10 | a failed Sheets write | recorded as it happened: either a missing Bills row or an Exceptions row naming the write |

`summary.txt` prints the rows and emails first and the PASS/FAIL lines after, so the claim can be checked against
the raw data in the same artifact.

## Running it

- Public repository: Actions minutes are free and unlimited on standard runners.
- Private repository: it spends the account's included minutes, roughly 6-8 per run at 25 minutes of ceiling.
- Nothing here needs a secret, a token or an account. There is no `secrets.*` in the workflow.

## What this does not prove

It does not prove the Google side. The stand-in accepts and records the calls the workflow makes, but it is not
Google: it does not check scopes, quotas, sheet permissions or Gmail sending limits. Live credential behaviour is
a separate fact, and any listing that mentions it should say so separately.
