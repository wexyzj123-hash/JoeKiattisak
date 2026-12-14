# Environment Store — Phase 1 (สโตร์กลาง + รายการขอราคา) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Ship a separate Flask app `envstore/` (port 5300) where the Environment department keeps the central emergency-equipment store on an immutable stock ledger (receive / issue / monthly count), sees Min/Max status, and turns every item at-or-below Min into a quote-request list (RFQ) — linked from the Hub and installable by the existing Windows scripts.

**Architecture:** New package `envstore/` mirroring `safety/` conventions (app factory, per-request SQLite connection, `ensure_schema`, CSRF, native accounts with first-run `/setup`), importing only `shared/` (never `safety/`). Stock balance is always `SUM(movements.qty)`; movements are append-only (DB triggers block UPDATE/DELETE). RFQ = list of lines (item, spec, wanted brand/type, qty) with no prices and no approval; receiving against RFQ lines writes receipt movements.

**Tech Stack:** Python 3.13, Flask 3, SQLite (WAL), Waitress, openpyxl (Excel export), Jinja templates reusing `shared/theme.css` + `shared/theme.js`, pytest.

**Spec:** `docs/superpowers/specs/2026-11-18-environment-store-design.md` (sections 5, 6, 11 and the user answers in section 12; UI per `docs/mockups/environment-store.html` tabs 0, 1–2 (dashboard), 4 (store), 6 (RFQ)).

## Global Constraints

- All user-visible text Thai; numbers/dates shown with Buddhist-era years (stored ISO / ค.ศ.).
- Separate app, separate DB: `envstore/data/envstore.db`, session cookie `aiat_envstore_session`, env vars `ENV_PORT` (default **5300**), `ENV_DATABASE`, `ENV_SECRET_KEY`, `ENV_PREFIX`, `ENVSTORE_URL` (Hub link seed). Import only from `shared/` (plus the standard library / Flask / openpyxl).
- Document number format `RFQ-YYMM-####` (ค.ศ. 2-digit year + month, sequence resets monthly, e.g. `RFQ-2611-0001`).
- Reorder rule: an item needs ordering when `balance <= effective_min`, where `min_qty IS NULL` (regulation "-") means effective min **0**; suggested qty = `max_qty − balance − on_order` (only if > 0), where `on_order` = Σ(`qty − received_qty`) over lines of RFQs in status `draft`/`sent`.
- RFQ has **no prices and no approval step**; statuses `draft → sent → received | closed`, plus `cancelled`.
- Ledger movements are immutable: corrections are new movements (`kind='adjust'`, reason required).
- Quantities are integers, 1 ≤ qty ≤ 1,000,000 for receive/issue/RFQ lines; counts 0 ≤ counted ≤ 1,000,000.
- Secrets only from env/.env; no model identifiers in commits or files; keep `prefers-reduced-motion` handling from `shared/theme.css`; Hub pages must not show "Safety 4.0".
- Commit trailers on every commit: `Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>` and `Claude-Session: https://claude.ai/code/session_014EQNQmJHP9a3NYCiw9Fuh7`. Push only to `claude/vibrant-knuth-8b04r0`; no PR unless asked. Full `pytest` must pass before each commit that touches code.

## Review Focus

1. **Issue more than balance / double-submit race** — issuing qty > balance is rejected with a Thai message and writes nothing; two sequential submits of the last units cannot drive balance negative. (Task 4)
2. **Bad quantities** — 0, negative, decimal, empty, text, `1e9`, > 1,000,000 are rejected on receive/issue/count/RFQ-line/receive-against-RFQ with no partial write. (Tasks 4, 5, 6, 7)
3. **Min "-" and Max < Min** — blank Min is stored NULL and treated as 0 (item at 0 is "หมด", item at 1 is OK); saving Max < Min or Max < 1 is rejected. (Tasks 3, 6)
4. **Duplicate RFQ / over-receipt** — creating an RFQ from suggestions twice yields no duplicate lines (on-order counted); receiving more than a line's remaining qty is rejected; receiving to completion flips status to `received`. (Tasks 6, 7)
5. **Text injection** — Thai/HTML/`<script>` in item names, specs, wanted-brand and notes is escaped in pages; Excel cells beginning `=`, `+`, `-`, `@` are written as text (prefixed `'`). (Tasks 6, 7)

---

### Task 1: App skeleton, database, shared assets

**Files:**
- Create: `envstore/__init__.py`, `envstore/app.py`, `envstore/db.py`, `envstore/schema.py`, `envstore/run.py`, `envstore/views/__init__.py`, `envstore/views/static_files.py`, `envstore/templates/base.html`, `envstore/data/.gitkeep`
- Create: `tests/envstore/__init__.py`, `tests/envstore/conftest.py`, `tests/envstore/test_app.py`
- Modify: `.gitignore` (ignore `envstore/data/*.db*`, `envstore/data/*.log`, `envstore/data/*.pid`)

**Interfaces:**
- Produces: `envstore.app.create_app(test_config: dict | None = None) -> Flask` (config keys `DATABASE`, `SECRET_KEY`, `URL_PREFIX`, `TESTING`; cookie `aiat_envstore_session`; session lifetime 8 h); `envstore.db.connect(path) -> sqlite3.Connection` (Row factory, WAL, `foreign_keys=ON`, busy timeout 15 s), `get_db()`, `init_app(app)`; `envstore.schema.ensure_schema(con)` (idempotent); `envstore.security.install_csrf(app)` + `csrf_token()` (same behaviour as `safety/security.py`: POST needs `_csrf` form field or `X-CSRF-Token`, else 400) — created here in `envstore/security.py`.
- Produces test fixtures in `tests/envstore/conftest.py`: `app` (TESTING, tmp DB, `SECRET_KEY="k"`), `client`, helper `csrf(client) -> str`.
- Static routes `/static/theme.css`, `/static/theme.js` served from `shared/`.

- [ ] **Step 1: Write failing tests** in `tests/envstore/test_app.py`: `test_app_boots_and_schema_created` (create_app works; `sqlite_master` has tables `users, app_settings, items, movements, stock_counts, stock_count_lines, rfqs, rfq_lines, doc_counters`); `test_theme_assets_served` (`/static/theme.css` and `/static/theme.js` → 200); `test_post_without_csrf_is_400`; `test_secret_key_required` (no `SECRET_KEY` and no `ENV_SECRET_KEY`/`SSO_SECRET` env → `RuntimeError`).
- [ ] **Step 2: Run** `pytest tests/envstore/test_app.py -v` → FAIL (module missing).
- [ ] **Step 3: Implement** the files above. `ensure_schema` creates **all** Phase-1 tables now (columns below) so later tasks only add code:
  - `users(id, username TEXT UNIQUE COLLATE NOCASE, name, role TEXT DEFAULT 'viewer', active INT DEFAULT 1, password_hash, created_at)`
  - `app_settings(key PK, value)`
  - `items(id, code UNIQUE NOCASE, name_th, name_en DEFAULT '', unit, min_qty INT NULL, max_qty INT NOT NULL, spec DEFAULT '', consumable INT DEFAULT 1, active INT DEFAULT 1, sort INT DEFAULT 0)`
  - `movements(id, item_id FK, kind CHECK IN ('receipt','issue','count_adjust','adjust'), qty INT NOT NULL CHECK(qty<>0), ref_type DEFAULT '', ref_id INT NULL, reason DEFAULT '', note DEFAULT '', user_id FK NULL, created_at DEFAULT localtime)` + `CREATE TRIGGER movements_no_update/no_delete BEFORE UPDATE/DELETE ... SELECT RAISE(ABORT,'movements are append-only')`
  - `stock_counts(id, count_date TEXT, user_id, created_at)`, `stock_count_lines(id, count_id FK, item_id FK, system_qty, counted_qty, movement_id NULL)`
  - `rfqs(id, number UNIQUE, status CHECK IN ('draft','sent','received','closed','cancelled') DEFAULT 'draft', supplier DEFAULT '', note DEFAULT '', created_by, created_at, sent_at NULL, closed_at NULL)`, `rfq_lines(id, rfq_id FK, item_id FK, spec DEFAULT '', brand_wanted DEFAULT '', qty INT, unit, reason DEFAULT '', received_qty INT DEFAULT 0)`
  - `doc_counters(key PK, n INT)`
  Secret key = `ENV_SECRET_KEY`, else `sha256("envstore-session:" + SSO_SECRET)`, else raise `RuntimeError`. `run.py` mirrors `safety/run.py` (loads `.env`, Waitress on `ENV_PORT` default 5300, prints `envstore พร้อมที่ http://0.0.0.0:<port>`). Apply `shared.timezone.apply_timezone()` and `shared.prefix.install_prefix` like Safety.
- [ ] **Step 4: Run** the new tests → PASS.
- [ ] **Step 5: Commit** `feat(envstore): app skeleton, schema and shared assets`.

---

### Task 2: Accounts, login, roles, user admin

**Files:**
- Create: `shared/loginguard.py` (moved `LoginGuard`; `safety/loginguard.py` becomes `from shared.loginguard import *  # noqa` re-export), `envstore/accounts.py`, `envstore/perms.py`, `envstore/views/auth.py`, `envstore/views/users.py`, `envstore/templates/{login,setup,users,layout}.html`, `envstore/nav.py`
- Modify: `envstore/app.py` (register blueprints, `load_user`, nav context processor), `envstore/security.py` (add `load_user`, `login_required`, `permission_required`)
- Test: `tests/envstore/test_auth.py`, `tests/envstore/test_users.py`, `tests/envstore/helpers.py` (`login(app, role="admin") -> client` with `client.uid`)

**Interfaces:**
- Consumes: `shared.auth.hash_password/check_password/safe_next/MIN_PASSWORD`, `shared.loginguard.LoginGuard` (same API as Safety: `locked_for`, `failed`, `ok`).
- Produces: `perms.PERMISSIONS = ("store.view","store.move","rfq.manage","items.manage","users.manage")`; `perms.ROLES = {"admin": all, "storekeeper": {"store.view","store.move","rfq.manage"}, "viewer": {"store.view"}}` with Thai labels `ROLE_TH`; `perms.can(user, perm) -> bool`; decorators `security.login_required`, `security.permission_required(perm)` (anonymous → redirect `/login?next=…`, lacking permission → 403); `accounts.create_user(db, *, username, name, password, role) -> int`, `accounts.validate_new(db, username, name, password, role) -> list[str]` (username `^[A-Za-z0-9._-]{3,32}$`, unique NOCASE, password ≥ `MIN_PASSWORD`, role in ROLES), `accounts.admin_exists(db) -> bool`.
- Routes: `GET/POST /setup` (only while no admin exists, else 404), `GET/POST /login` (redirects to `/setup` if no admin; lockout 429 via `LoginGuard`), `POST /logout`, `GET /admin/users`, `POST /admin/users` (create), `POST /admin/users/<id>` (change role/active/new password; cannot deactivate or demote the last active admin).
- `nav.MENU` groups: «ภาพรวม» (หน้าแรก), «สโตร์กลาง» (ยอดคงเหลือ, รับเข้า, จ่ายออก, นับสต็อก), «จัดซื้อ» (รายการขอราคา), «ผู้ดูแลระบบ» (รายการอุปกรณ์, ผู้ใช้งาน); items hidden without permission.

- [ ] **Step 1: Write failing tests**: `test_setup_creates_first_admin_then_404`; `test_login_ok_and_wrong_password` (wrong → no session, generic Thai message); `test_login_lockout_after_5_failures_429`; `test_next_param_rejects_external_url` (`next=//evil.com` → `/`); `test_anonymous_redirects_to_login`; `test_viewer_gets_403_on_admin_users`; `test_cannot_demote_or_deactivate_last_admin`; `test_create_user_validation_errors` (bad username, short password, duplicate name differing only in case); `test_safety_loginguard_reexport_still_works` (import `safety.loginguard.LoginGuard is shared.loginguard.LoginGuard`).
- [ ] **Step 2: Run** `pytest tests/envstore/test_auth.py tests/envstore/test_users.py -v` → FAIL.
- [ ] **Step 3: Implement** as listed. Layout = sidebar/topbar markup copied in shape from `safety/templates/layout.html` (classes from `shared/theme.css`: `.shell .sidebar .nav-sec .nav-item .topbar .content .card .kpis`), brand «Environment Store» + wordmark via `shared.brand`; no search box, no pending dialog. Login/setup pages are simple centered `.card` forms (no Safety mascot art).
- [ ] **Step 4: Run** the new tests plus `pytest tests/safety/test_accounts.py tests/safety/test_auth*.py -q` (Safety unaffected) → PASS.
- [ ] **Step 5: Commit** `feat(envstore): accounts, login and roles`.

---

### Task 3: Item master (regulation seed + admin editing)

**Files:**
- Create: `envstore/items.py`, `envstore/views/items.py`, `envstore/templates/items_admin.html`
- Modify: `envstore/schema.py` (call `items.seed_regulation_items(con)` when `items` is empty), `envstore/app.py` (register blueprint)
- Test: `tests/envstore/test_items.py`

**Interfaces:**
- Produces: `items.REGULATION_ITEMS` — the 11 rows of regulation 7.7.1 as `(name_th, unit, min, max, consumable)`: พลั่ว (Shovel) ชิ้น 1/2 non-consumable; ผ้าถู (Absorbent Clothes) ผืน 100/600 consumable; รองเท้าบูท (Boots) คู่ 1/4 non; ถุงมือยาง (Rubber Gloves) คู่ 2/12 consumable; ถุงขยะ (Bag) แพ็ค 1/12 consumable; โรลปลั๊กไฟ (Power Plug Roll) ม้วน 1/2 non; สายยาง (Tube) ม้วน **None**/1 non; ปั๊มสูบน้ำ (Pump) เครื่อง 1/2 non; สลิงผ้าใบ (Webbing Sling) เส้น **None**/1 non; ไฟฉาย (Spot light) ชิ้น 1/2 non; กระสอบทราย (Sand Bag) กระสอบ 200/600 consumable; codes `EQ-01`…`EQ-11`.
- `items.effective_min(row) -> int` (`min_qty or 0`); `items.validate_item(form, existing_id=None, db=None) -> tuple[dict, list[str]]` (name required ≤ 120, unit required ≤ 20, min blank→None else int ≥ 0, max int ≥ 1, `max >= effective_min`, code unique NOCASE); `items.save_item(db, data, item_id=None) -> int`; `items.list_items(db, include_inactive=False) -> list[Row]` ordered by `sort, id`.
- Routes (permission `items.manage`): `GET /admin/items`, `POST /admin/items` (create), `POST /admin/items/<id>` (edit incl. `active`, `spec`, `consumable`).

- [ ] **Step 1: Write failing tests**: `test_seed_has_11_items_with_regulation_values` (asserts the table above incl. tube/sling `min_qty IS NULL`); `test_seed_is_idempotent_on_second_ensure_schema`; `test_blank_min_saved_as_null_and_effective_min_zero`; `test_max_below_min_rejected` (`min=5,max=3` → error, row unchanged); `test_max_zero_rejected`; `test_duplicate_code_case_insensitive_rejected`; `test_item_name_with_script_tag_is_escaped_in_admin_page` (`<script>alert(1)</script>` appears as `&lt;script&gt;`); `test_storekeeper_cannot_open_items_admin_403`.
- [ ] **Step 2: Run** `pytest tests/envstore/test_items.py -v` → FAIL.
- [ ] **Step 3: Implement** the functions and the admin page (table + inline edit forms, per mockup tab 4 columns without balances).
- [ ] **Step 4: Run** → PASS.
- [ ] **Step 5: Commit** `feat(envstore): item master seeded from regulation 7.7.1`.

---

### Task 4: Stock ledger — balances, receive, issue, history

**Files:**
- Create: `envstore/ledger.py`, `envstore/fmt.py`, `envstore/views/store.py`, `envstore/templates/{store,item_history,move_form}.html`
- Modify: `envstore/app.py` (register blueprint; Jinja filters `th_date`, `qty`)
- Test: `tests/envstore/test_ledger.py`, `tests/envstore/test_store_views.py`

**Interfaces:**
- Produces: `ledger.MAX_QTY = 1_000_000`; `ledger.parse_qty(raw, *, allow_zero=False) -> int` raising `ValueError(thai_message)` for empty, non-digits, decimals, negatives, `1e9`, > MAX_QTY, and 0 unless `allow_zero`; `ledger.balance(db, item_id) -> int`; `ledger.balances(db) -> dict[int, int]`; `ledger.receive(db, item_id, qty, *, user_id, ref_type="", ref_id=None, note="") -> int` (movement id, `kind='receipt'`, +qty); `ledger.issue(db, item_id, qty, *, user_id, note="", to_whom="") -> int` — opens `BEGIN IMMEDIATE`, re-reads balance, raises `ledger.InsufficientStock(balance)` if `qty > balance`, writes `kind='issue'` with `−qty`; `ledger.adjust(db, item_id, delta, *, reason, user_id) -> int` (reason required, `delta != 0`, result balance must stay ≥ 0); `ledger.history(db, item_id, limit=200) -> list[Row]` newest first; `ledger.status(item_row, balance) -> str` in `{"หมด","ถึง Min","ต่ำกว่า Min","ปกติ"}` (`balance == 0` → หมด; `balance < effective_min` → ต่ำกว่า Min; `balance == effective_min` (and > 0) → ถึง Min; else ปกติ); `fmt.th_date(iso) -> str` (e.g. `2026-11-19` → `19 พ.ย. 2569`), `fmt.th_datetime(iso)`.
- Routes: `GET /store` (table per mockup tab 4: #, item, unit, Min, Max, balance, bar, status chip — status also as text, not colour only), `GET /store/items/<id>` (history), `GET/POST /store/receive`, `GET/POST /store/issue` (form: item select of active items, qty, note; issue also “ผู้รับ”) — permission `store.move` for POST/forms, `store.view` for lists.

- [ ] **Step 1: Write failing tests** (`test_ledger.py`): `test_receive_increases_balance`; `test_issue_decreases_balance`; `test_issue_more_than_balance_raises_and_writes_nothing` (receive 3, issue 4 → `InsufficientStock`, balance 3, movement count unchanged); `test_second_issue_of_last_units_rejected` (receive 2, issue 2 ok, issue 1 → raises, balance 0); `test_parse_qty_rejects_bad_values` (parametrize `""`, `"0"`, `"-1"`, `"1.5"`, `"abc"`, `"1e9"`, `"1000001"`, `" "`; accepts `"1"`, `"1000000"`); `test_movements_are_append_only` (raw `UPDATE`/`DELETE` raises `sqlite3.IntegrityError`); `test_adjust_requires_reason_and_cannot_go_negative`; `test_status_labels` (min NULL: bal 0→หมด, 1→ปกติ; min 100: 85→ต่ำกว่า Min, 100→ถึง Min, 101→ปกติ); `test_th_date_buddhist_year`. (`test_store_views.py`): `test_store_page_lists_11_items_with_status_text`; `test_issue_form_rejects_excess_with_thai_message_and_no_movement`; `test_receive_then_history_shows_row`; `test_viewer_can_see_store_but_not_post_receive_403`.
- [ ] **Step 2: Run** `pytest tests/envstore/test_ledger.py tests/envstore/test_store_views.py -v` → FAIL.
- [ ] **Step 3: Implement.** `parse_qty` messages Thai (e.g. «จำนวนต้องเป็นจำนวนเต็มตั้งแต่ 1 ถึง 1,000,000»). Movement writes commit inside the function; views call them and flash result. The bar = Max-scaled div with Min tick, `role="img"` + `aria-label` stating balance/Min/Max.
- [ ] **Step 4: Run** → PASS.
- [ ] **Step 5: Commit** `feat(envstore): immutable stock ledger with receive/issue/history`.

---

### Task 5: Monthly stock count

**Files:**
- Create: `envstore/counts.py`, `envstore/templates/count.html`
- Modify: `envstore/views/store.py` (routes), `envstore/ledger.py` (kind `count_adjust` already in schema)
- Test: `tests/envstore/test_counts.py`

**Interfaces:**
- Consumes: `ledger.parse_qty(raw, allow_zero=True)`, `ledger.balance`, `ledger.balances`.
- Produces: `counts.record_count(db, entries: dict[int, str], *, reasons: dict[int, str], user_id, count_date: str) -> tuple[int, list[str]]` — `entries` maps item_id → raw counted text; blank entries are skipped (item not counted this time); for each counted item compute `system_qty` and difference; if difference ≠ 0 a non-blank reason is required (else error, **nothing** saved); on success writes one `stock_counts` row, one `stock_count_lines` row per counted item (also for zero difference) and a `count_adjust` movement (qty = difference, `ref_type='count'`, `ref_id=count_id`, reason) for each non-zero difference, all in one transaction; returns `(count_id, [])` or `(0, errors)`.
- Routes: `GET/POST /store/count` (permission `store.move`): table of active items with system qty, input for counted qty, reason input; `GET /store/counts` list of past counts with number of differences.

- [ ] **Step 1: Write failing tests**: `test_count_matching_system_writes_line_but_no_movement`; `test_count_difference_creates_count_adjust_movement_and_new_balance_equals_counted`; `test_difference_without_reason_saves_nothing` (no count row, no movements); `test_blank_entries_are_skipped`; `test_counted_value_validation` (`"-3"`, `"2.5"`, `"x"` → errors, nothing saved; `"0"` accepted); `test_count_page_reasons_escaped` (reason `<b>x</b>` stored, rendered escaped on `/store/counts` detail).
- [ ] **Step 2: Run** `pytest tests/envstore/test_counts.py -v` → FAIL.
- [ ] **Step 3: Implement** `record_count` inside one `BEGIN IMMEDIATE` transaction; view flashes «บันทึกการนับแล้ว — ปรับยอด N รายการ».
- [ ] **Step 4: Run** → PASS.
- [ ] **Step 5: Commit** `feat(envstore): monthly stock count with reasoned adjustments`.

---

### Task 6: Reorder suggestions and RFQ drafting

**Files:**
- Create: `envstore/reorder.py`, `envstore/rfq.py`, `envstore/views/rfq.py`, `envstore/templates/{rfq_list,rfq_detail,rfq_suggest}.html`
- Modify: `envstore/app.py` (register blueprint)
- Test: `tests/envstore/test_reorder.py`, `tests/envstore/test_rfq.py`

**Interfaces:**
- Consumes: `ledger.balances`, `items.effective_min`, `ledger.parse_qty`.
- Produces: `reorder.on_order(db) -> dict[int, int]` (item_id → Σ(qty−received_qty) over lines of RFQs with status `draft`/`sent`, never negative); `reorder.suggestions(db) -> list[dict]` each `{item_id, name_th, unit, spec, balance, min, max, on_order, qty, reason}` for active items with `balance <= effective_min` and `max − balance − on_order > 0`, `reason` like «ต่ำกว่า Min (85 / Min 100)» / «ถึง Min» / «หมด»; `rfq.next_number(db, today) -> str` (`RFQ-YYMM-####`, atomic via `doc_counters` key `rfq-YYMM`); `rfq.create_from_suggestions(db, *, user_id, item_ids: list[int] | None = None) -> int` (lines from current suggestions, optionally filtered; raises `ValueError("ไม่มีรายการที่ต้องขอราคา")` if none; status `draft`); `rfq.update_lines(db, rfq_id, lines: list[dict]) -> list[str]` (draft only; each `{line_id, brand_wanted, spec, qty}`; qty via `parse_qty`; `brand_wanted`/`spec` ≤ 300 chars); `rfq.add_line(db, rfq_id, item_id, qty)`/`rfq.remove_line(db, rfq_id, line_id)` (draft only); `rfq.mark_sent(db, rfq_id, supplier: str)` (draft → sent, needs ≥ 1 line, sets `sent_at`); `rfq.cancel(db, rfq_id)` (draft/sent → cancelled).
- Routes (permission `rfq.manage`; list/detail visible with `store.view`): `GET /rfq`, `GET /rfq/suggest` (preview + button «สร้างรายการขอราคา (N รายการ)»), `POST /rfq/new`, `GET /rfq/<id>`, `POST /rfq/<id>/lines`, `POST /rfq/<id>/send`, `POST /rfq/<id>/cancel`.

- [ ] **Step 1: Write failing tests** (`test_reorder.py`): `test_suggests_only_items_at_or_below_min` (seed ledger: cloths 85, gloves 2, tube 0, roll 1, flashlight 1, others above → exactly those 5, qty = max − balance: 515, 10, 1, 1, 1; roll/flashlight reason «ถึง Min», tube «หมด»); `test_tube_with_blank_min_not_suggested_at_balance_1_but_at_0`; `test_on_order_reduces_and_removes_suggestion` (draft RFQ covering full qty → item no longer suggested; partial cover → smaller qty); `test_inactive_item_never_suggested`. (`test_rfq.py`): `test_create_from_suggestions_makes_draft_with_lines_and_number_format` (regex `^RFQ-\d{4}-0001$`, second RFQ same month `-0002`); `test_double_create_does_not_duplicate_lines` (second call raises «ไม่มีรายการที่ต้องขอราคา», still one RFQ); `test_update_lines_rejects_bad_qty_and_over_length_and_changes_nothing`; `test_lines_locked_after_sent_and_send_requires_a_line`; `test_cancel_releases_on_order` (cancelled RFQ no longer counts, suggestion reappears); `test_rfq_page_escapes_brand_and_spec_html` (`<script>` in brand → `&lt;script&gt;`); `test_viewer_cannot_post_rfq_403`.
- [ ] **Step 2: Run** `pytest tests/envstore/test_reorder.py tests/envstore/test_rfq.py -v` → FAIL.
- [ ] **Step 3: Implement.** `create_from_suggestions` runs in `BEGIN IMMEDIATE` and recomputes suggestions inside the transaction (so concurrent clicks cannot double-create). Detail page columns per mockup tab 6: #, item, spec from regulation (`items.spec`), wanted type/brand input, qty input, unit, reason.
- [ ] **Step 4: Run** → PASS.
- [ ] **Step 5: Commit** `feat(envstore): reorder suggestions and RFQ drafting`.

---

### Task 7: Receive against RFQ, Excel export, print view

**Files:**
- Create: `envstore/rfq_export.py`, `envstore/templates/rfq_print.html`
- Modify: `envstore/rfq.py`, `envstore/views/rfq.py`, `envstore/templates/rfq_detail.html`
- Test: `tests/envstore/test_rfq_receive.py`, `tests/envstore/test_rfq_export.py`

**Interfaces:**
- Consumes: `ledger.receive`, `ledger.parse_qty`, `rfq.*` from Task 6.
- Produces: `rfq.receive_lines(db, rfq_id, received: dict[int, str], *, user_id) -> list[str]` — status must be `sent`; for each line with non-blank value: `parse_qty`, reject if `> qty − received_qty` («เกินจำนวนที่ค้างรับ»); all-or-nothing in one transaction; each accepted line increments `received_qty` and writes a `receipt` movement (`ref_type='rfq'`, `ref_id=rfq_id`, note = RFQ number); afterwards status becomes `received` (+`closed_at`) when every line has `received_qty >= qty`; `rfq.close(db, rfq_id, reason: str)` (sent → `closed`, reason required, remaining qty stops counting as on-order); `rfq_export.to_xlsx(db, rfq_id) -> bytes` (sheet «ขอราคา»: header block with number, date (พ.ศ.), supplier; table columns: ลำดับ, รายการ, ข้อกำหนด, ชนิด/ยี่ห้อที่ต้องการ, จำนวน, หน่วย, เหตุผล; every string cell whose first char is one of `= + - @` is written with a leading `'`; no price columns); `rfq_export.safe_cell(value: str) -> str`.
- Routes: `POST /rfq/<id>/receive`, `POST /rfq/<id>/close`, `GET /rfq/<id>/export.xlsx` (download `RFQ-YYMM-####.xlsx`), `GET /rfq/<id>/print` (clean A4 HTML for browser «พิมพ์/บันทึก PDF», no sidebar).

- [ ] **Step 1: Write failing tests**: `test_receive_partial_updates_balance_and_keeps_status_sent`; `test_receive_all_lines_sets_status_received_and_closed_at`; `test_receive_more_than_remaining_rejected_nothing_written` (two lines, first valid second excessive → balances/lines unchanged); `test_receive_bad_values_rejected` (`0`, `-1`, `1.5`, `abc`); `test_receive_on_draft_or_cancelled_rejected`; `test_close_requires_reason_and_stops_on_order`; `test_received_rfq_returns_item_to_normal_status_in_store_page`; `test_safe_cell_prefixes_formula_chars` (`=SUM(A1)`, `+1`, `-1`, `@x` → `'`-prefixed; Thai text unchanged); `test_xlsx_contains_lines_and_no_price_column` (open with openpyxl: header row, line count, “ราคา” absent); `test_xlsx_formula_injection_in_brand_field_is_text`; `test_print_view_has_no_sidebar_and_lists_lines`.
- [ ] **Step 2: Run** `pytest tests/envstore/test_rfq_receive.py tests/envstore/test_rfq_export.py -v` → FAIL.
- [ ] **Step 3: Implement.** Use openpyxl (already in requirements); Thai column widths set; print template reuses `base.html` without layout.
- [ ] **Step 4: Run** → PASS.
- [ ] **Step 5: Commit** `feat(envstore): RFQ receiving, Excel export and print view`.

---

### Task 8: Dashboard home

**Files:**
- Create: `envstore/dash.py`, `envstore/templates/home.html`, `envstore/views/home.py`
- Modify: `envstore/app.py` (register `home` blueprint at `/`)
- Test: `tests/envstore/test_dash.py`, `tests/visual/` is not extended (see Step 5)

**Interfaces:**
- Consumes: `ledger.balances`, `ledger.status`, `reorder.suggestions`.
- Produces: `dash.summary(db) -> dict` with `{"item_count", "at_min_count", "out_count", "open_rfq_count", "low_items": list[dict] (≤ 5, lowest balance/Min ratio first, each with name_th, balance, min, max, status), "recent_movements": list[Row] (≤ 8)}`; `GET /` (login required) renders KPI cards (รายการทั้งหมด / ถึงหรือต่ำกว่า Min / หมดสต็อก / ใบขอราคาที่ค้าง), «สโตร์กลาง — ต่ำสุด 5 อันดับ» with button to `/rfq/suggest` (permission `rfq.manage` only), «เคลื่อนไหวล่าสุด», and a placeholder card «ตู้ฉุกเฉิน — เฟส 2» stating cabinet dashboard arrives later (no fake data).

- [ ] **Step 1: Write failing tests**: `test_summary_counts_match_ledger` (same 5 low items scenario as Task 6; `at_min_count == 5` including tube at 0 counted once as `out_count`, i.e. `out_count == 1` and `at_min_count == 5`); `test_home_requires_login`; `test_home_hides_create_rfq_button_for_viewer`; `test_home_empty_store_shows_all_zero_without_error` (fresh seeded DB: all balances 0 → `out_count` counts items with `balance == 0` = 11, no exception).
- [ ] **Step 2: Run** `pytest tests/envstore/test_dash.py -v` → FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** → PASS.
- [ ] **Step 5: Visual check:** with Playwright (`NODE_PATH=$(npm root -g) node`) screenshot `/`, `/store`, `/rfq/<id>` in light and dark at 1280×900 and 375×800, confirm no horizontal overflow and chips readable (status always has text). Fix CSS in `envstore/assets/envstore.css` (create, served by a route in `envstore/views/static_files.py`) — keep colours from existing theme tokens.
- [ ] **Step 6: Commit** `feat(envstore): dashboard home`.

---

### Task 9: Deployment integration and Hub link

**Files:**
- Modify: `tools/ports.py` (`DEFAULTS["ENV_PORT"] = 5300`, `show`/`inuse` include it), `tools/service.py` (third service «Environment Store», `envstore/run.py`, log/pid in `envstore/data/`), `tools/make_env.py` (writes `ENV_PORT`, `ENV_SECRET_KEY`, `ENVSTORE_URL=http://{host}:{env_port}`; optional 4th/5th CLI args unchanged — add `env_port` as the **last** optional arg), `tools/selfcheck.py` (loads `envstore` app with temp DB), `tools/backup.py` (also back up `envstore.db`), `tools/build_release.py` (`INCLUDE_DIRS += ("envstore",)`; write `envstore/data/.keep`), `hub/schema.py` (`LINK_SEEDS += (("ENVSTORE_URL", "envstore", "Environment Store", 40),)`, `LEGACY_DEFAULTS` unchanged), `deploy/windows/*.bat` + `READ_ME_FIRST.txt` (mention port 5300 and log file), `.env.example`, `README.md`, `docs/` (add `docs/manual/envstore-admin.md` — 1 page: first setup, items, receive/issue/count, RFQ flow)
- Test: `tests/deploy/test_install_tools.py` (extend), `tests/deploy/test_service.py` (extend), `tests/hub/test_link_apps.py` (extend), `tests/envstore/test_release.py`

**Interfaces:**
- Consumes: `tools.ports.read_ports(env_path) -> dict` (now with `ENV_PORT`); `hub.schema.seed_link_apps(con, env, hub_port, probe)`.
- Produces: `tools.service.services()` returns three entries named `Hub`, `Safety`, `Environment Store`; `read_ports` default `{"HUB_PORT":5000,"SAFETY_PORT":5200,"ENV_PORT":5300}`; ports.py `show` prints `"<HUB> <SAFETY> <ENV>"` — **update every caller in `deploy/windows/*.bat` that parses this output** and the existing test expectations in the same commit.

- [ ] **Step 1: Write failing tests**: `test_read_ports_defaults_include_env_port_5300`; `test_services_lists_environment_store_with_own_log_and_pid` (paths under `envstore/data/`); `test_make_env_writes_env_port_secret_and_envstore_url` (secret ≥ 32 hex chars, URL uses chosen host/port, existing `.env` untouched); `test_seed_link_apps_adds_envstore_button_link_mode_link_from_env` (`{"ENVSTORE_URL": "http://10.0.0.9:5300/"}` → row `key='envstore'`, name «Environment Store», `link_mode='link'`; `javascript:` URL skipped; existing admin-edited row not overwritten); `test_release_zip_contains_envstore_and_data_keep_but_no_db` (run `tools.build_release.files()`; includes `envstore/app.py`, excludes `*.db`, tests, `.env`); `test_selfcheck_loads_envstore` (import path works with temp DB).
- [ ] **Step 2: Run** the listed test files → FAIL on the new assertions.
- [ ] **Step 3: Implement** all modifications; keep `.bat` CRLF handling as in `build_release`. Confirm `install.bat` port-suggestion logic chooses a free port for `ENV_PORT` starting at 5300 (extend via `ports.py suggest 5300 <hub> <safety>`).
- [ ] **Step 4: Run** `pytest -q` (**entire suite**) → all pass (baseline 1405 + new).
- [ ] **Step 5: Smoke run** (real processes, this container): `python tools/make_env.py localhost 5000 5200` in a temp copy, `python tools/service.py start`, `curl` `http://127.0.0.1:5300/setup` → 200 and Hub `/` lists «Environment Store» button; `python tools/service.py stop`. Record in the commit body that real Windows `.bat` execution was **not** verified.
- [ ] **Step 6: Build** `python tools/build_release.py` → new zip contains `envstore/`; send zip to the user later (deliverable pattern).
- [ ] **Step 7: Commit** `feat(envstore): service integration, installer and Hub link`.

---

## Self-review (run before execution)

- **Spec coverage:** accounts/roles (§5) → T2; item master + Min "-" (§6, answer 1) → T3; ledger/receive/issue (§6) → T4; monthly count (§8 partial; control list is Phase 2) → T5; reorder at Min + RFQ without price/approval (answers 1, 3) → T6–T7; dashboard store part (mockup tab 2, store half) → T8; Hub link, service.py, installer, release (§5, §11 Phase 1) → T9. **Deferred to Phase 2/3 by design:** cabinet inspection, requisition/issue-from-shortage, QR, sand-cart loadout (answer 2), reminders, Microsoft 365 intake, cabinet half of the dashboard.
- **Type consistency:** `parse_qty` (T4) used by T5–T7; `ledger.status` strings used by T4 views and T8; `rfq.*` signatures in T6 consumed in T7; `reorder.suggestions` dict keys used by T6 views and T8.
- **Proportion:** plan intentionally lists signatures, schema columns and test names/assertions only; bodies are left to the implementer.
