# Environment Store — Phase 2 (ตรวจตู้ · ใบขอเบิก · แจ้งเตือน · แดชบอร์ดตู้) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:executing-plans (inline) or superpowers:subagent-driven-development. Steps use `- [ ]`.

**Goal:** Add monthly cabinet inspection (web/mobile, QR-opened), supervisor (SV) confirmation, automatic requisition (ขอเบิก) → issue → restock confirmation, in-app reminders, the all-cabinet dashboard and the Control List — on top of Phase 1.

**Architecture:** Extend `envstore/` (same conventions). Cabinets have a per-cabinet standard list (`cabinet_items`, admin-editable → covers the admin-defined sand-cart loadout). An inspection counts **good** quantities per item (+ condition for non-consumables); resubmitting before SV confirmation supersedes the previous one; SV confirmation locks it and ensures one requisition per inspection. Issuing uses Phase 1 `ledger.issue`. Reminders are generated idempotently (dedupe key) by `reminders.run(db, today)` called by a background thread.

**Tech Stack:** unchanged + `qrcode` (SVG QR, pure Python).

**Spec:** `docs/superpowers/specs/2026-11-18-environment-store-design.md` §7–8, §13 (review of form, 19 Nov); mockup tabs 1–3, 5 in `docs/mockups/environment-store.html`; Forms design `docs/mockups/ms-forms-design.html` (Microsoft Forms intake itself is **Phase 3**).

## Global Constraints
- Phase 1 constraints still apply (Thai UI, commit trailers, full pytest before commit, no PR, integers 1–1,000,000, escaping, push only to `claude/vibrant-knuth-8b04r0`).
- Period = `YYYY-MM` (ค.ศ.), display Buddhist era. Inspection due window: days 1–`inspection_due_day` (setting, default 7).
- QR token = `HMAC-SHA256(SECRET_KEY, code|period)` hex[:12]; accepted for the current and previous period; the QR opens `/inspect/<code>?t=<token>` and still requires login.
- Roles added: `inspector` (submit inspections, view), `supervisor` (confirm inspections of cabinets whose `unit` equals the user's `unit`; admin may confirm any). `users.unit` text column.
- Counted quantity = number of **good, usable** items. Shortage = `max(0, required − counted)`. Requisition = shortages only.

## Review Focus
1. Resubmit after SV confirmation, or confirm twice → rejected / idempotent (no second requisition). (T2, T3)
2. Issue more than stock or more than requested → rejected, partial issue allowed, nothing half-written. (T4)
3. Wrong/old/missing QR token or other-period cabinet → refused; supervisor of another unit cannot confirm. (T1, T3)
4. Bad quantities (0 allowed for counts; negative, decimal, unicode digits, >1,000,000) on inspection/issue → rejected without partial write. (T2, T4)
5. Reminder job run twice the same day creates no duplicate notifications; inactive cabinets never reminded. (T5)

### Task 1: Schema, cabinets admin, QR
**Files:** modify `envstore/schema.py`, `perms.py`, `nav.py`, `app.py`; create `envstore/cabinets.py`, `envstore/views/cabinets.py`, templates `cabinets_admin.html`, `cabinet_qr.html`; tests `tests/envstore/test_cabinets.py`.
**Interfaces:** tables `cabinets(id, code UNIQUE NOCASE, name_th, plant, unit, active)`, `cabinet_items(cabinet_id, item_id, required_qty, PK(cabinet_id,item_id))`, `users.unit`; `cabinets.DEFAULT_STANDARD = {"พลั่ว":1,"ผ้าถู":50,"รองเท้าบูท":2,"ถุงมือยาง":4,"ถุงขยะ":5,"โรลปลั๊กไฟ":1,"สายยาง":1,"ไฟฉาย":1}`; `cabinets.seed_demo_cabinets(con)` NOT used (no fake data) — cabinets are created by admin; `cabinets.create(db, code, name, plant, unit, copy_from=None)` (standard from DEFAULT_STANDARD or copied cabinet); `cabinets.qr_token(secret, code, period)`, `cabinets.token_ok(secret, code, token, today)`; routes `/admin/cabinets` (list/create/edit standard), `/admin/cabinets/<id>/qr` (SVG QR + code). Permission `cabinets.manage` (admin).
- [ ] Tests: create copies default standard; copy_from copies another's; duplicate code rejected; token valid current/previous month, invalid for others/other cabinet; QR page 403 for non-admin; required_qty validated (0..1,000,000, ascii).
### Task 2: Inspections (submit, supersede)
Files: `envstore/inspections.py`, `views/inspections.py`, templates `inspect_form.html`, `inspections_list.html`, `inspection_detail.html`; tests `test_inspections.py`. Tables `inspections(id, cabinet_id, period, inspector_id, status CHECK IN ('submitted','confirmed','superseded'), checks TEXT, note, submitted_at, confirmed_by, confirmed_at)`, `inspection_lines(id, inspection_id, item_id, required_qty, counted_qty, condition)`.
Interfaces: `inspections.submit(db, cabinet_id, user_id, counts: dict[item_id,str], conditions: dict, checks: list[str], note) -> tuple[int, list[str]]` (all-or-nothing; counts 0..1,000,000 ascii; non-consumables need condition in ok/damaged/missing; supersedes earlier `submitted` of same cabinet+period; refuses if a `confirmed` exists for the period); `inspections.shortages(db, inspection_id) -> list[dict]`. Routes: `GET/POST /inspect/<code>` (token required via `?t=` for GET and hidden field for POST; permission `inspect.submit`), `/inspections`, `/inspections/<id>`.
- [ ] Tests: submit ok; supersede keeps one active; bad qty variants write nothing; after confirmed → refuse; wrong token 403/redirect; shortages calc; page escapes note.
### Task 3: SV confirmation + requisition creation
Files: `envstore/requisitions.py` (create part), `views/inspections.py` (confirm route). Tables `requisitions(id, number UNIQUE, cabinet_id, inspection_id UNIQUE, status CHECK IN ('open','issued','confirmed','cancelled'), pickup_at, created_at, issued_at, confirmed_by, confirmed_at)`, `requisition_lines(id, requisition_id, item_id, qty_needed, qty_issued DEFAULT 0, reason)`.
Interfaces: `requisitions.ensure_for_inspection(db, inspection_id, user_id) -> int | None` (idempotent; None if no shortage); `inspections.confirm(db, inspection_id, user) -> list[str]` (status submitted only; user is admin or supervisor with `unit == cabinet.unit`; sets confirmed, then ensure requisition). Number `RQ-YYMM-####`. Routes `POST /inspections/<id>/confirm`, `POST /inspections/<id>/request` (inspector button «ขอเบิกของที่ขาด», creates the same requisition).
- [ ] Tests: confirm locks + creates one requisition; confirm twice → error, still one; button then confirm → still one; other-unit supervisor refused; no shortage → no requisition.
### Task 4: Requisition handling (appointment, issue, restock confirmation)
Files: `requisitions.py`, `views/requisitions.py`, templates `requisitions_list.html`, `requisition_detail.html`; tests `test_requisitions.py`.
Interfaces: `requisitions.set_pickup(db, rid, when_iso, user_id)`; `requisitions.issue(db, rid, qtys: dict[line_id,str], user_id) -> list[str]` (each ≤ remaining need and ≤ balance; partial allowed; all-or-nothing; writes `ledger.issue` with ref `req`; status `issued` when all lines `qty_issued>=qty_needed`, else stays `open`); `requisitions.confirm_restock(db, rid, user_id)` (status issued or open-with-some-issued → confirmed). Permissions: `req.manage` (storekeeper/admin) for pickup/issue; confirm by inspector/supervisor/storekeeper.
- [ ] Tests: partial issue; over-need and over-stock rejected nothing written; pickup stored + shown; confirm; bad qty variants; viewer 403.
### Task 5: Notifications and reminders
Files: `envstore/notify.py`, `reminders.py`, `views/notifications.py`, template `notifications.html`, bell in `layout.html`, thread in `run.py`; tests `test_reminders.py`. Table `notifications(id, user_id, title, link, dedupe_key UNIQUE, created_at, read_at)`; settings `inspection_due_day`.
Interfaces: `notify.push(db, user_ids, title, link, dedupe_key)`; `notify.unread_count(db, user_id)`; `reminders.run(db, today) -> int` (created count): inspection due day 1 / overdue to inspectors+supervisors of each active cabinet without submission; awaiting-SV >1 day to supervisors of the unit; new requisition and pickup-tomorrow to storekeepers/inspector/SV; idempotent via dedupe keys. Events from T2–T4 call `notify.push`.
- [ ] Tests: run twice → same count; inactive cabinet skipped; unread/mark read; bell badge count; notification page lists own only.
### Task 6: Cabinet dashboard and Control List
Files: `envstore/cabdash.py`, `views/cabdash.py`, templates `cabinets_dash.html`, `control_list.html`; extend `home.html`; tests `test_cabdash.py`.
Interfaces: `cabdash.matrix(db, period, plant=None) -> dict` (rows per cabinet: latest non-superseded inspection of the period, cells good/short/damaged/not-submitted, overdue flag, last date); KPIs; `cabdash.control_list(db, fiscal_year) -> list` (per item: Max, Min, per month: cabinets inspected count, RFQs created count); Excel export for both. Routes `/cabinets` (dashboard + filters plant/period), `/cabinets/export.xlsx`, `/control-list`, `/control-list.xlsx`. Home page cabinet card replaced with live KPIs.
- [ ] Tests: matrix cells for submitted/confirmed/none; overdue flag after due day; plant filter; control list counts; Excel safe_cell reuse; home shows KPIs.
### Task 7: Deploy, docs, review
`requirements.txt += qrcode>=7.4,<8`; manual `docs/manual/envstore-admin.md` phase-2 section; rebuild zip; full pytest; final independent review; fix pass.
