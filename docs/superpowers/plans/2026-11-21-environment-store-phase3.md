# Environment Store — Carry-over completion + Phase 3 (Microsoft 365 auto-intake)

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:executing-plans (inline). Steps use `- [ ]`.

**Goal:** (A) Close every open item left after Phases 1–2; (B) build Phase 3: anonymous Microsoft Forms → Power Automate → SharePoint list → Microsoft Graph pull → staging table → auto-accept rules → inspection, with Excel/CSV fallback, status page and IT setup guide.

**Architecture:** Same `envstore/` conventions. Staging table `intake_rows` (raw JSON, dedupe by `external_id`) is the single door for Graph, Excel and CSV. Rules engine decides `accepted` / `needs_review` / `rejected`; accepted rows call the existing `inspections.submit` (extended with `employee_id`, `inspector_name`, `source`). Graph client is a thin class over an injectable HTTP function (tested with fakes); it uses the **delta query** with a stored `deltaLink` (idea adopted from Microsoft's listItem delta + industry change-feed practice) instead of ad-hoc time filters. Secrets (tenant/client id/secret) are write-only, stored encrypted via `shared/secretbox.py`.

**Spec:** `docs/superpowers/specs/2026-11-18-environment-store-design.md` §9–10, §13; `docs/mockups/ms-forms-design.html`.

## Research notes (ideas adopted — no third-party code copied)
Web search found **no open-source GitHub project that matches** "emergency-cabinet inspection + central store"; closest are InvenTree (MIT; stock locations, stock-take, low-stock, purchase orders, barcode), Snipe-IT (scheduled audits, min-qty alerts), and commercial QR inspection apps (one QR per cabinet, signed PDF report, compliance dashboard, scan-distance check). Adopted/improved: signed-PDF-style **inspection print sheet**; **printable QR label sheet**; **delta-query intake** with resync handling; **spot-audit sampling** flag; compliance dashboard (already built). Not adoptable: geofenced scan (anonymous Forms gives no location).

## Open-item register (user asked: finish all)
| # | Item | Task |
|---|---|---|
| 1 | Count compares against balance at submit, not the shown system qty | A1 |
| 2 | RFQ draft «ลบ» discards other unsaved edits | A1 |
| 3 | Excel `'` prefix cosmetic (+ − @) | A1 |
| 4 | Admin password reset doesn't end old sessions | A1 |
| 5 | Concurrent create races (setup/user/item/cabinet) → 500 | A1 |
| 6 | users update not one transaction | A1 |
| 7 | Direct receipt doesn't reduce open RFQ (warn + link) | A1 |
| 8 | Restock confirm: same person who issued / any unit; partial issue closes silently | A2 |
| 9 | `inspection_due_day` has no admin UI | A2 |
| 10 | Missing reminders: «ถึง Min», «ครบกำหนดนับสต็อก», notify inspector on SV confirm | A2 |
| 11 | Central cannot edit a confirmed result (reopen with reason + audit) | A2 |
| 12 | KPI await_confirm counts all periods/inactive cabinets | A2 |
| 13 | QR URL built from Host header | A2 |
| 14 | `missing` condition accepted with count ≥ required | A2 |
| 15 | Inspection print sheet (signature lines) + QR label sheet | A2 |
| 16 | Email/Teams delivery of notifications | A3 |
| 17 | Phase 3 intake (all of §9) | B1–B5 |
| — | NOT doable here: real Windows .bat run, real SMTP/Teams/Microsoft 365 tenant, HawkScan (no API key), migrating old-system data | report |

## Global Constraints
Phase 1–2 constraints apply (Thai UI, ASCII-digit parsing, commit trailers, full pytest before commit, no PR, push only to `claude/vibrant-knuth-8b04r0`, escaping, no secrets in logs/DB plaintext). Graph traffic only to `login.microsoftonline.com` and `graph.microsoft.com` over HTTPS; reject any `@odata.nextLink`/`deltaLink` on other hosts. Intake never writes to the stock ledger.

## Review Focus
1. Forged/replayed/duplicate Forms rows (unknown employee, wrong/expired QR token, other cabinet, repeated Response ID, flood from one employee) never auto-accept and never vanish silently. (B2)
2. Malicious payload values (huge numbers, unicode digits, HTML/script, formula strings, 1 MB text, wrong types, missing columns) are rejected or escaped; Excel/CSV upload limits (size, rows, type). (B2, B4)
3. Graph client: nextLink/deltaLink pointing to another host (SSRF), token failure, 429/5xx retry, resync (410) and half-completed pages leave no duplicate/lost rows; secret never logged or shown. (B3)
4. Accepted row = same state machine as web submission (supersede before SV confirm, refuse after confirm). (B2)
5. Reopen/confirm/restock rules cannot be bypassed by other roles or by direct POST. (A2)

## Tasks
- **A1** Phase-1 carry-overs (#1–#7). **A2** Phase-2 carry-overs (#8–#15). **A3** Email/Teams delivery (#16) via outbox table + worker (SMTP_*/TEAMS_WEBHOOK_URL env, per-user email, test-send button).
- **B1** Registry + schema: `inspectors(employee_id UNIQUE, name, unit, active)`, `intake_rows`, `intake_runs`, `inspections.source/employee_id/inspector_name`, `shared/secretbox.py`, M365 settings page (write-only secrets).
- **B2** Rules engine `intake.process_row(db, row)`; sampling for spot audit; notifications for needs_review.
- **B3** `msgraph.py` client (delta, paging, retry, host allow-list) + `intake.pull(db, client)` + poller thread.
- **B4** Excel/CSV import + `/intake` status page (run now, accept/reject with reason, audit list).
- **B5** Docs: `docs/manual/envstore-m365-setup.md` (SharePoint columns, Power Automate steps, Entra app, firewall, IT request), SharePoint column CSV download, Forms pre-filled-URL helper; final review.
