# TNA Planner: Product & Build Plan

**Product:** TNA Planner (Time & Action Planner) for Frappe / ERPNext
**Target:** Frappe Marketplace (community app), built first for **v16**, then backported to **v15**
**Repo:** `github.com/Auriga-Tech/tna_management`, branch `version-16`
**Reference implementation:** `avanti_tna` (package `hns_tna`), built for Avanti Overseas on v15 (studied at commit `8097304`)
**Status:** Approved 2026-11-19. v1.0 built on `main` / `version-16`; see section 11 for what is in and what is left.

Legend used throughout: ✅ already built in avanti_tna (reuse/refactor) · 🟡 partly built · ❌ gap (new work)

---

## 1. What TNA is and who this product serves

A **Time & Action (T&A / TNA) plan** is the list of critical activities between order confirmation and dispatch. Each activity gets a planned window, worked out from the order or delivery date, an owner, and a way to prove it is done. The plan is then tracked as **planned vs actual** so delays are seen early enough to protect the delivery date.

It started in apparel export, but the same pattern holds for any **make-to-order / engineer-to-order / private-label** business where an order passes through approvals, sourcing, production and QC gates.

| Industry | Typical TNA activities |
|---|---|
| Apparel / Textile / Home textiles | Tech pack, lab dip, strike-off, proto/fit/PP sample approval, fabric & trims PO, in-house, cutting, sewing, finishing, inline/final inspection, ex-factory |
| Home décor / Handicraft / Furniture (hard goods) | Design approval, sample, material sourcing, carpentry/metal work, finishing, packaging artwork, drop test, inspection, container booking |
| Footwear / Leather | Last & pattern, leather sourcing, sample rounds, cutting, stitching, lasting, QC, packing |
| Engineering / Fabrication (ETO/MTO) | Drawing approval, BOM release, RM procurement, machining, sub-contract, FAI / PPAP, inspection, dispatch |
| Pharma / Nutraceutical contract manufacturing | Artwork approval, API/excipient procurement, batch manufacturing, QC release, COA, dispatch |
| Food / FMCG private label | Recipe approval, packaging artwork, shelf-life test, trial batch, production, lab release |
| Electronics (EMS) | BOM review, component sourcing, PCB fab, SMT, testing, burn-in, packing |
| Printing / Packaging | Artwork/proof approval, plate/die making, board procurement, printing, converting, dispatch |

**Design principle:** nothing industry-specific is hard-coded. Industries come as **optional preset packs** (activities and templates) that a user loads from settings and then edits.

### Personas

| Persona | Needs |
|---|---|
| **Merchandiser / Planner** | Create plans from orders, pick or adjust the template, watch risk |
| **Activity owner** (purchase, production, QA, design, logistics) | See "my activities due", update status quickly, give a delay reason |
| **Department head / Manager** | Escalations, owner performance, at-risk orders |
| **Management** | Dashboard: on-time %, orders at risk, delay root causes |
| **Customer / Supplier** (later phase) | Portal view of milestones; suppliers update their own activities |

---

## 2. What avanti_tna has built today (summary)

### 2.1 Doctypes

| Doctype (current) | Purpose |
|---|---|
| **TNA Task** | Activity master: name, order, `template_doctype` (which ERPNext doctype closes it), `task_sub_type` (hard-coded: Fabric/Trims/Circles/Yarns/Packing Materials). One activity per doctype + sub-type |
| **TNA Template** + **TNA Template Item** | Template with category (hard-coded Soft Line/Hard Line). Rows: task, days_from_start, task_days |
| **TNA Ownership** + **TNA Ownership Item** | Owner matrix keyed by Merchant (Sales Person) + HNS Product Division + HNS Site Location, giving task → user |
| **TNA Planner** + **TNA Planner Item** | The plan: base document (dynamic), document no, item, packed item, SO line ref, qty, dates, template, ownership, status (Open/Rejected), planned/actual start-end, actual days, doc status, remarks, delay remark |
| **TNA Action History** | Child table log of actions (doctype, doc id, date, remark, delay remark) |
| **HNS QC Template** / **HNS QC Template Details** / **QC Checklist** | QC checklist template, copied onto ERPNext Task |
| **HNS TNA Master** | Generic master (mode = Site Location / Product Division / Sub Transaction Mode) |

### 2.2 Flows built

1. **Create plans from Sales Order** ✅: an SO button opens a dialog listing every line, including packed items, and lets the user pick a template per line. Templates are filtered by the item's product-division category. One planner is created per SO line, and duplicates are skipped.
2. **Ownership resolution** ✅: resolved per line from SO merchant team + item division + SO site location. Fails loudly if a template task has no owner.
3. **Date calculation** 🟡: forward only, `start = base_date + days_from_start`, `end = start + task_days - 1`. The base date is the SO `transaction_date` or `po_date`, chosen by a parameter. **Holiday calendar logic exists but is disabled**, so it uses calendar days only.
4. **Delivery-date guard** ✅: blocks a template if any task ends after the SO delivery date.
5. **ERPNext Task + ToDo per activity** ✅: on planner save, it creates one `Task` and one `ToDo` (assigned to owner) per row. Rows removed from the planner delete their Task and ToDo.
6. **Task → Planner sync** ✅: when a Task's status or dates change, it writes the actual start/end, actual days, remarks and a history row back to the planner.
7. **Transaction linking** 🟡: PO, PR, MR, Work Order, BOM, Production Plan and Sales Invoice carry custom fields (planner, task, status, remarks, delay remark, at header and item level). On save/submit they stamp actual dates = **today** onto the planner row and log history. The user **picks the planner and task manually** on each document.
8. **Existing BOM auto-complete** ✅: if a default BOM already exists for the item, the BOM activity is marked complete at creation.
9. **Change template on SO** ✅: swaps the template for existing planners, keeps progress on tasks present in both, adds new tasks, removes dropped ones, and re-checks the delivery-date guard.
10. **Bulk task status update** ✅: from the SO, for a given activity and owned by the current user, set Open/Working/Completed with dates in bulk.
11. **SO cancel guard** ✅: blocks SO cancel while TNA tasks are not Cancelled, with an option to cancel all TNA tasks in one go.
12. **Planner grid colouring** ✅: green = done on time, orange = done late, red = overdue, white = pending.
13. **Delay remark** ✅: shown on Task when today is past the planned end.
14. **Parameters** 🟡: `TNA Automation`, `TNA Planning Date Based On`, `TNA Flexible Parameter`, read from the external `hns_common` app.

### 2.3 Client-specific coupling that must NOT go into the generic app

- Dependency on the `hns_common` app (`read_parameter`) and its `HNS Parameters`, `HNS Product Division`, `HNS Site Location`.
- SO custom fields `custom_merchant_team`, `custom_merchant_name`, `hns_site_location`, `po_date`; Item `custom_hns_product_division`, `custom_old_item_code`; Item Customer Detail `custom_ref_name` (SQU).
- Hard-coded selects: template category Soft/Hard Line, task sub-types Fabric/Trims/Circles/Yarns/Packing.
- Task fields `custom_catalogue_name`, `custom_dv_no`, carton/CBM logic in Sales Order JS.
- About 120 fixture custom fields across 10 doctypes, installed whether used or not.

### 2.4 Technical issues found (do not carry forward)

| # | Issue | Impact |
|---|---|---|
| 1 | Activities are matched to ERPNext Tasks **by subject (name string)** | A renamed or repeated activity breaks the sync or matches the wrong row |
| 2 | Plan data duplicated in TNA Planner Item **and** ERPNext Task, with sync code in both directions | Drift and complex code (most of the change-template code exists only to keep them in step) |
| 3 | `hooks.py` `doc_events` uses keys like `"tna_planner"` and `"task"` as event names | Those are not Frappe events, so they never fire (dead config) |
| 4 | `read_parameter()` runs at **module import** in `custom_porder.py` | Settings changes need a restart to apply |
| 5 | Action history rows inserted as child docs via `doc.parent = …; save()` | Bypasses the parent's validation and versioning; fragile |
| 6 | `db_set("tna_status", …)` on TNA Planner Item, which has no `tna_status` field | Likely error or silent no-op |
| 7 | `get_document_items` builds the table name from a request filter with an f-string | SQL injection risk |
| 8 | Whitelisted create/update methods run with `ignore_permissions=True` and no permission check | Any logged-in user can create or alter plans |
| 9 | Actual dates are always stamped as **today**, not the document's posting/transaction date | Back-entered documents record wrong actuals |
| 10 | Client JS forbids past actual dates | Can't record work done yesterday; hard-coded, not a setting |
| 11 | Plan status is only Open/Rejected; sets Task status to `Rejected`, which is not in the app's fixtures | Unclear lifecycle; possible validation error |
| 12 | ~90% of the code is repeated across 7 `custom_*.py` and 12 JS files | Hard to maintain or extend |
| 13 | No scheduler, notifications, reports, dashboard, or tests | No proactive alerting |

---

## 3. Product scope: generic TNA Planner

### 3.1 Core concepts

```
TNA Activity (master)            "PP Sample Approval", "Fabric PO", "Final Inspection"
      │
TNA Template ──< TNA Template Activity   sequence, duration, dependency, lag, owner role
      │
      ▼  (applied to a reference: Sales Order line / SO / Quotation / Project / Work Order / Item / manual)
TNA Plan ──< TNA Plan Activity (standalone doc, one per activity)
                   │  planned / baseline / revised / actual dates, owner, status, RAG
                   ├── linked ERPNext documents (PO, MR, WO, QI, DN, SI …) → auto-progress
                   ├── checklist, approval rounds, attachments, comments, assignment (ToDo)
                   └── TNA Activity Log (every status/date change)
```

**Key design decision (recommended):** make **TNA Plan Activity a standalone doctype** linked to TNA Plan, rather than a child table mirrored into ERPNext Task.

- One source of truth, so avanti's two-way Task sync code goes away.
- It works with Frappe's built-in assignment (ToDo), comments, attachments, followers, permissions, and the **List / Report / Kanban / Calendar / Gantt views** with no custom work.
- The plan form still shows all activities in an editable grid and Gantt (custom HTML component).
- Mirroring to ERPNext Project/Task stays available as a **setting**, for companies that run Projects.

### 3.2 Doctype map (new generic names)

| New doctype | Type | Replaces (avanti) | Notes |
|---|---|---|---|
| **TNA Settings** | Single | `hns_common` parameters | Every behaviour switch (section 5) |
| **TNA Reference DocType** | Child of Settings | hard-coded SO logic | Which doctypes can own a plan and how their fields map |
| **TNA Linked DocType** | Child of Settings | 7 `custom_*.py` files + fixtures | Which transactions progress activities, on which event, with which date field |
| **TNA Escalation Level** | Child of Settings | none | Overdue escalation ladder |
| **TNA Activity Group** | Master | `task_sub_type` select | Sampling, Sourcing, Production, Quality, Logistics… user-defined |
| **TNA Activity** | Master | TNA Task | Activity definition and completion rule |
| **TNA Template Category** | Master | Soft/Hard Line select | User-defined (Apparel, Hard Goods, Engineering…) |
| **TNA Template** | Master | TNA Template | Plus scheduling direction, holiday list, versioning |
| **TNA Template Activity** | Child | TNA Template Item | Plus predecessors, dependency type, lag, qty-based duration |
| **TNA Template Rule** | Master | division-category filter | Auto-picks a template by item group / customer / qty / lead time |
| **TNA Responsibility Rule** | Master | TNA Ownership | Owner matrix keyed on configurable dimensions |
| **TNA Responsibility Rule Item** | Child | TNA Ownership Item | Activity → user / role / employee, plus backup and escalation user |
| **TNA Plan** | Document | TNA Planner | Header, lifecycle, health, Gantt |
| **TNA Plan Activity** | Document (standalone) | TNA Planner Item + ERPNext Task | Single source of truth per activity |
| **TNA Plan Activity Document** | Child of Plan Activity | header/item custom fields | Documents that progressed this activity (doctype, name, qty, date) |
| **TNA Activity Log** | Document (log) | TNA Action History | Immutable audit trail |
| **TNA Delay Reason** | Master | free-text delay remark | With responsibility category (Internal / Customer / Supplier / External) |
| **TNA Checklist Template** + Item | Master + Child | HNS QC Template | Per-activity checklist |
| **TNA Activity Checklist** | Child of Plan Activity | QC Checklist | Filled checklist |
| **TNA Approval Round** | Child of Plan Activity | none | Sample/artwork/drawing approval iterations |
| **TNA Plan Revision** | Document | none | Baseline snapshots and re-plan history with reason |
| **TNA Industry Preset** | (JSON files in app) | none | Loadable starter packs |

Dropped: **HNS TNA Master** (replaced by standard ERPNext dimensions and the configurable rules).

### 3.3 Field-level design (main doctypes)

**TNA Activity**
- `activity_name`, `activity_group` (Link), `description`, `disabled`
- `default_duration_days`, `default_owner_role`, `default_department`
- `is_milestone`, `is_critical` (always shown in the matrix / customer view), `is_mandatory` (cannot be skipped)
- **Completion rule:** `completion_mode` = Manual / Linked Document / Checklist / Approval / Quality Inspection / Custom Handler
  - Linked Document: `linked_doctype`, `trigger_event` (Save / Submit / Status change), `match_condition` (filters JSON, e.g. item group = Fabric; this replaces the hard-coded sub-type), `completion_basis` (First document / Quantity ≥ x% of plan qty / All lines), `actual_date_field` (posting_date / transaction_date / today)
  - Checklist: `checklist_template`
  - Approval: `max_approval_rounds`, `approver_role`
- `auto_complete_if_exists` (generalises the BOM "Already BOM Exists!" rule), `requires_attachment`, `requires_remarks_on_completion`
- `color`, `icon` (Gantt / matrix display)

**TNA Template**
- `template_name`, `template_category`, `company`, `is_default`, `disabled`, `version` (auto-increments on edit once used)
- `scheduling_direction` = Forward from start / Backward from target, overriding settings
- `day_mode` = Calendar / Working days, `holiday_list` (blank = company default)
- `minimum_lead_time_days` (computed: critical-path length), `buffer_days`
- Applicability: `applicable_item_groups`, `applicable_customers` / customer groups, `reference_doctypes` (table MultiSelect)
- Child **TNA Template Activity**: `activity`, `sequence`, `predecessors` (one or more rows), `dependency_type` (FS / SS / FF / SF), `lag_days` (can be negative), `offset_days` (for simple templates without dependencies; keeps avanti's "days from start" model working), `duration_days`, `duration_basis` (Fixed / Per quantity: `qty_per_day` with min/max), `owner_role_override`, `alert_before_days`, `is_mandatory`, `is_milestone`
- Actions: **Duplicate**, **Validate** (cycle check, critical path), **Preview Schedule** (enter a date and qty to see the Gantt)

**TNA Plan**
- `naming_series`, `company`, `plan_title`
- Reference: `reference_doctype`, `reference_name`, `reference_row` (line-level), `item_code`, `item_name`, `variant_of`, `qty`, `uom`, `party_type` + `party` (Customer or Supplier), `party_reference` (customer PO no)
- Dates: `order_date`, `start_date`, `target_date` (delivery / ex-factory), `planned_end_date`, `projected_end_date` (forecast), `slack_days`
- `tna_template` (+ `template_version` snapshot), `responsibility_rule`, `scheduling_direction`, `holiday_list`
- `plan_owner` (merchandiser / planner), `department`, plus any accounting dimensions
- Lifecycle `status`: Draft → Planned → In Progress → Completed; also On Hold, Cancelled
- `health` (RAG): On Track / At Risk / Delayed, plus `progress_percent`, `delayed_activity_count`, `revision_no`, `baseline_locked`
- HTML: Gantt + activity grid + legend

**TNA Plan Activity** (standalone)
- `tna_plan`, `activity`, `activity_group`, `sequence`, `predecessors`, `is_milestone`, `is_critical_path`
- Dates: `baseline_start` / `baseline_end` (frozen at activation), `planned_start` / `planned_end` (current), `actual_start` / `actual_end`, `duration_days`, `actual_days`, `total_float`
- `status`: Not Started / In Progress / Pending Approval / Completed / Rejected / On Hold / Skipped / Cancelled
- `health` (RAG), `delay_days`, `delay_reason` (Link), `delay_remarks`, `remarks`, `progress_percent`
- `owner_user`, `owner_role`, `backup_user`; assignment through standard ToDo
- Children: linked documents, checklist, approval rounds
- Denormalised for list/report speed: `reference_doctype`, `reference_name`, `party`, `item_code`, `target_date`, `company`

---

## 4. Functional flows and behaviour

### 4.1 Setup flow (first run)

```mermaid
flowchart LR
  A[Install app] --> B[Setup page: pick industry presets]
  B --> C[Activities + Templates created]
  C --> D[TNA Settings: reference doctypes, linked doctypes, scheduling, notifications]
  D --> E[Responsibility Rules: who owns what]
  E --> F[Template Rules optional]
  F --> G[Ready: create plans]
```

- ❌ **Setup wizard page** with industry preset packs (Apparel, Home Textiles, Hard Goods/Furniture, Footwear, Engineering MTO, Pharma CMO, Food private label, Electronics EMS). Each pack is a JSON fixture of Activity Groups, Activities and 1–3 Templates, loaded only on request.
- ❌ Enabling a doctype under *TNA Linked DocType* **creates only that doctype's custom fields at runtime** (`create_custom_fields`). Disabling it hides them. Uninstall removes them. This replaces avanti's fixed ~120 fixture fields.

### 4.2 Plan creation flow

```mermaid
flowchart TD
  SO[Sales Order submitted / button] --> G{Plan granularity setting}
  G -->|per line| L[one plan per SO line]
  G -->|per item template| V[one plan per variant_of: colours/sizes share a plan]
  G -->|per document| D[one plan per SO]
  L & V & D --> T[Template: Template Rule match → default → user picks in dialog]
  T --> R[Responsibility Rule match → owners per activity]
  R --> S[Scheduling engine: forward/backward, deps, holidays]
  S --> C{Fits target date?}
  C -->|yes| P[Plan in Draft / Planned]
  C -->|no| O[Overflow policy: Block / Warn / Compress / Allow as At Risk]
  P --> A[Activate: baseline frozen, ToDos assigned, notifications start]
```

| Feature | Avanti | Generic behaviour |
|---|---|---|
| Create from Sales Order (dialog, per line, packed items) | ✅ | Kept, driven by *TNA Reference DocType* config so the same dialog works for Quotation, Opportunity, Project, Work Order, Purchase Order (supplier-side TNA) and Item (new product development) |
| Manual plan (no reference) | 🟡 (form exists, SO-oriented) | Fully supported |
| Auto-create on submit | ❌ | Setting per reference doctype: Off / Auto with rule-matched template / Prompt |
| Plan granularity | ❌ (always per line) | Setting: per document / per line / per item / per item template (`variant_of`) / per item group |
| Template auto-selection | 🟡 (filter by division category) | **Template Rules**: match on item group, customer/customer group, order type, qty range, lead-time window, priority |
| Duplicate-plan guard | ✅ | Kept, scoped by reference + row + granularity key |
| Owner resolution | ✅ (fixed 3 keys) | **Responsibility Rules** on configurable dimensions (Company, Customer, Customer Group, Item Group, Territory, Sales Person, Department, Branch, any custom Link field). Most specific match wins; fallback owner from settings |
| Missing owner | ✅ (throws) | Setting: Block / Assign to fallback user / Assign to plan owner |
| Target date guard | ✅ (block) | Overflow policy setting (below) |
| Bulk create from SO list view | ❌ | List-view action "Create TNA Plans" for multiple orders |

### 4.3 Scheduling engine

| Capability | Avanti | Plan |
|---|---|---|
| Forward from start date | ✅ (offset model) | Kept; offset model still supported |
| **Backward from target date** (standard for export) | ❌ | Latest finish = target − buffer, scheduled backwards along dependencies |
| Base date choice | 🟡 (2 hard-coded fields) | Per reference doctype: any date field (transaction_date, po_date, delivery_date, custom field) |
| Dependencies (FS/SS/FF/SF + lag) | ❌ | Yes, multiple predecessors, cycle detection |
| Critical path & float | ❌ | Computed; critical activities highlighted |
| Working days / holidays | 🟡 (code exists, disabled) | Setting: Calendar / Working days; holiday list from Template → Settings → Company default; message if the list does not cover the date range |
| Qty-based duration | ❌ | `qty / qty_per_day`, clamped to min/max |
| Overflow (end after target) | ✅ block only | Setting: **Block / Warn / Auto-compress** (shrink non-fixed durations proportionally, never below min) / **Allow and mark At Risk** |
| Backward plan starting in the past | ❌ | Setting: Block / Warn / Shift start to today and forward-schedule |
| Duration convention | `end = start + days − 1` | Setting `count_start_day` (inclusive, default on, matches avanti) |

### 4.4 Execution: how activities progress

**Manual update** ✅ (via ERPNext Task) → **directly on TNA Plan Activity**: from the form, the "My TNA Activities" list, a quick-update dialog, or bulk update.

**Automatic progress from ERPNext documents** 🟡 → fully generic:

1. *TNA Linked DocType* says, e.g.: Purchase Order · Submit · date field `transaction_date` · item-level linking on.
2. *TNA Activity* "Fabric PO" says: linked doctype Purchase Order, condition `item_group = Fabric`, basis "Qty ≥ 100% of required".
3. When a PO is submitted, the app finds the plan by:
   - **Auto-link (new):** following ERPNext's own references, e.g. PO Item → `sales_order` / `sales_order_item`, MR Item → `sales_order`, Work Order → `sales_order` / `sales_order_item`, DN/SI Item → `so_detail`, PR Item → `purchase_order` → SO. No manual picking needed.
   - **Manual link (kept from avanti):** `tna_plan` / `tna_plan_activity` fields on the document or its rows, filtered to open activities for that doctype.
   - Setting `linking_mode`: Auto / Manual / Auto with manual override.
4. The activity gets: actual start = first linked doc's date, progress % from qty, completed when the basis is met. Actual date = **the document's date field** (fixes avanti issue #9), not today.
5. **On cancel of the linked document**, its contribution is reversed and the activity reopens (setting).
6. A log entry is written for each step.

Built-in completion handlers for: Material Request, Purchase Order, Purchase Receipt, Supplier Quotation, BOM, Production Plan, Work Order, Job Card, Stock Entry (Manufacture / Material Transfer), Quality Inspection (Accepted), Delivery Note, Sales Invoice, Shipment, Packing Slip. Other apps can register more through a hook (section 7).

**Other execution behaviour**

| Behaviour | Avanti | Plan (setting-controlled where noted) |
|---|---|---|
| Activity status set | Open/Working/Completed/Cancelled (Task) | Not Started / In Progress / Pending Approval / Completed / Rejected / On Hold / Skipped / Cancelled |
| Predecessor enforcement | ❌ | Setting: Off / Warn / Block starting an activity before its predecessors finish |
| Back-dated actuals | ❌ (blocked in JS) | Setting: allow, with max back-days; future actual dates always blocked |
| Delay reason when late | 🟡 (free text, optional) | Setting: mandatory delay reason (master) when actual or forecast end > planned end |
| Remarks / attachment on completion | ❌ | Per activity + global setting |
| Skip non-mandatory activity | ❌ | With reason; excluded from on-time KPIs |
| Approval rounds (sample, artwork, drawing) | ❌ | Submit → Approved / Rejected with comments; rejection opens round N+1 and recalculates successors; round count reported |
| Checklist | 🟡 (QC template on Task) | Generic checklist per activity; completion can require all items checked |
| Quality Inspection | ❌ | Activity completes when a linked QI is Accepted |
| Existing-document auto-complete | ✅ (BOM only) | Any activity with `auto_complete_if_exists` |
| Owner-only update | ❌ | Setting: only assigned owner / backup / TNA Manager can update |
| Bulk update | ✅ (by SO + task, own tasks) | Kept and generalised: filter by plan, reference, activity, owner, due window |
| Planner colours | ✅ | Kept as RAG with configurable colours and At-Risk threshold |

### 4.5 Re-planning, baseline and change handling

| Behaviour | Avanti | Plan |
|---|---|---|
| Baseline | ❌ | Frozen on activation; planned dates may move later, baseline does not; variance reported against baseline |
| Successor shifting when an activity slips | ❌ | Setting: None / Suggest (shows impact, user confirms) / Auto-shift |
| Projected end / forecast | ❌ | Recomputed on every update; drives health |
| Change template on a live plan | ✅ | Kept: matched activities keep progress, matching is by **activity ID** (not subject) |
| Revision history | ❌ | *TNA Plan Revision* snapshot with reason; setting: reason required, approval needed after N revisions |
| Reference target date changes (e.g. SO delivery date) | ❌ | Setting: Ignore / Notify plan owner / Prompt re-plan / Auto re-plan |
| Reference qty changes | ❌ | Recalculate qty-based durations and qty-based completion (setting) |
| Reference cancelled | ✅ (block / cancel all) | Setting: Block until plans cancelled / Ask / Auto-cancel plans |
| Reference closed / on hold | ❌ | Plans follow: On Hold / Closed (setting) |
| Plan On Hold | ❌ | Pauses alerts; resume re-schedules from today (setting) |

### 4.6 Notifications and escalation ❌ (all new)

- **Due soon:** X days before planned end (global default, overridable per template activity).
- **Due today / overdue:** daily, with configurable repeat frequency.
- **Escalation ladder** (child table): after N days overdue → notify plan owner / owner's manager (Employee `reports_to`) / role / specific user.
- **Daily digest** per user at a set time: my activities due today, this week, and overdue.
- **Events:** plan created/activated, assignment, approval requested, approval rejected, plan turned At Risk or Delayed, target date changed.
- **Channels:** System Notification, Email; WhatsApp/SMS via a hook (no hard dependency).
- Built on scheduler jobs plus Frappe Notification Log; email templates are editable *Email Template* records.

### 4.7 Views, dashboards, reports

| Item | Avanti | Plan |
|---|---|---|
| Plan form grid with colours | ✅ | Kept, plus an embedded **Gantt** (frappe-gantt, shipped with Frappe) showing baseline vs actual bars and the critical path |
| Workspace "TNA Planner" | ❌ | Shortcuts, number cards (Active plans, At Risk, Delayed, Due this week, Overdue), charts |
| **My TNA Activities** | 🟡 (ToDo list) | List/Kanban of TNA Plan Activity assigned to me, quick-update buttons |
| Calendar view | ❌ | Standard calendar on TNA Plan Activity (planned dates) |
| Gantt across plans | ❌ | Standard Gantt view on TNA Plan Activity, filterable by customer/order |
| **TNA Matrix report** (rows = plans/orders, columns = activities, cells = planned/actual dates coloured by RAG) | ❌ | Core report, the classic T&A view; exportable to Excel |
| Delay Analysis | ❌ | Delay days by activity / owner / department / delay-reason category, plus a Pareto chart |
| Owner Performance | ❌ | On-time %, average delay, open/overdue counts per user and department |
| Activity Lead-Time Analysis | ❌ | Planned vs actual duration per activity, to tune templates |
| Plans at Risk / OTD forecast | ❌ | Projected end vs target per order/customer |
| Plan dashboard links | ✅ (Task, PO, PR, WO, SI) | Built from the linked-document records, so every progressed doctype shows up |
| Print format | ❌ | TNA plan print / PDF to share with customers |

### 4.8 Roles and permissions

| Role | Rights |
|---|---|
| **TNA Manager** | Settings, templates, rules, all plans, override locks, approve revisions |
| **TNA Planner** | Create/edit plans and activities they own or plan; re-plan |
| **TNA Activity Owner** | Read plans they are on; update their own activities |
| **TNA Viewer** | Read-only plans and reports |

- Company-level User Permissions are honoured. Optional "plan owner sees only own plans" via `permission_query_conditions` (setting).
- Every whitelisted API checks permissions; no blanket `ignore_permissions` (fixes avanti issue #8).

### 4.9 Later phases (not v1)

- ❌ **Customer portal:** customers see milestone status of their orders (only milestones flagged customer-visible).
- ❌ **Supplier portal:** suppliers update the activities they own (supplier-side TNA from a Purchase Order).
- ❌ Capacity-aware scheduling: production duration from workstation/line capacity.
- ❌ Plan comparison and template tuning suggestions from historical actuals.
- ❌ Mobile-optimised quick-update page.

---

## 5. TNA Settings (everything configurable)

### 5.1 General
| Setting | Options / default |
|---|---|
| Enable TNA Planner | ✔ |
| Plan naming series | `TNA-.YYYY.-` |
| Default company, default template category | Link |
| Fallback activity owner | User |
| Missing owner policy | Block / Fallback user / Plan owner |
| Plan approval required before activation | Off (can use Frappe Workflow instead) |

### 5.2 Reference DocTypes (child table, one row per source document)
| Column | Example (Sales Order) |
|---|---|
| Reference DocType | Sales Order |
| Enabled | ✔ |
| Granularity | Per line / Per item template / Per document / Per item group |
| Start/base date field | `transaction_date` (or `po_date` etc.) |
| Target date field | `delivery_date` (line-level `delivery_date` when per line) |
| Qty field, Party field, Party reference field | `qty`, `customer`, `po_no` |
| Create mode | Manual button / Auto on submit / Prompt on submit |
| Default template | Link |
| On cancel | Block / Ask / Auto-cancel plans |
| On target date change | Ignore / Notify / Prompt re-plan / Auto re-plan |
| On qty change | Ignore / Recalculate |

### 5.3 Linked DocTypes (child table, documents that progress activities)
| Column | Example |
|---|---|
| DocType | Purchase Order |
| Enabled (creates/hides custom fields) | ✔ |
| Trigger event | Submit |
| Actual date field | `transaction_date` |
| Item-level linking | ✔ |
| Auto-link via ERPNext references | ✔ |
| Reverse on cancel | ✔ |

### 5.4 Scheduling
| Setting | Options / default |
|---|---|
| Default scheduling direction | Forward / **Backward** |
| Day mode | Calendar days / **Working days** |
| Holiday list source | Template → Settings → Company default |
| Count start day in duration | ✔ |
| Overflow policy (end > target) | Block / **Warn** / Auto-compress / Allow as At Risk |
| Past-start policy (backward plan starts before today) | Block / **Warn** / Shift to today |
| Default buffer days before target | 0 |
| Successor shifting when activity slips | None / **Suggest** / Auto |

### 5.5 Execution
| Setting | Options / default |
|---|---|
| Linking mode | **Auto with manual override** / Auto / Manual |
| Predecessor enforcement | Off / **Warn** / Block |
| Allow back-dated actual dates | ✔, max back-days 7 |
| Delay reason mandatory when late | ✔ |
| Remarks mandatory on completion | ✘ |
| Only owner (or backup / manager) can update | ✔ |
| Allow skipping non-mandatory activities | ✔ |
| Default completion basis for linked docs | First document / Qty % (threshold 100) |

### 5.6 Assignment & integration
| Setting | Options / default |
|---|---|
| Create ToDo assignments | ✔ |
| Assignment timing | At activation / **When predecessors complete (just-in-time)** |
| Responsibility dimensions | Table of fields used by Responsibility Rules |
| Mirror to ERPNext | **None** / Task only / Project + Tasks |

### 5.7 Health & notifications
| Setting | Options / default |
|---|---|
| At-Risk threshold | Forecast slip > 0 days, or due within N days and not started |
| RAG colours | Green / Amber / Red / Grey (editable) |
| Enable notifications, channels | ✔ System + Email |
| Remind before due (days) | 2 |
| Overdue reminder frequency | Daily |
| Daily digest time | 09:00 |
| Escalation levels | Child table: after N overdue days → plan owner / reports-to / role / user |

---

## 6. Gap summary: avanti_tna vs generic plan

| Area | Built in avanti | Gap to build |
|---|---|---|
| Masters | Activity, Template, Ownership, QC checklist | Activity groups, template categories, delay reasons, template rules, generic responsibility rules, dependencies, completion rules |
| Plan creation | From SO lines incl. packed items; duplicate guard; template change | Other reference doctypes, granularity options, auto-create, rule-based template, list-view bulk create |
| Scheduling | Forward offset, calendar days, delivery guard | Backward scheduling, dependencies, critical path, working days, qty-based durations, overflow/past-start policies |
| Execution | Manual Task updates, bulk update, manual doc linking for 7 doctypes, BOM auto-complete | Standalone activity doc, auto-linking via ERPNext references, qty-based completion, document-date actuals, reverse on cancel, approvals, QI, checklist rules, predecessor checks |
| Change control | Template change, SO cancel guard | Baseline, revisions, successor shift, forecast, target/qty change handling, on-hold |
| Alerts | Delay-remark visibility only | Reminders, overdue, escalation, digest, event notifications |
| Visibility | Coloured grid, plan dashboard links | Gantt, workspace, number cards, TNA Matrix, delay/owner/lead-time/OTD reports, print format |
| Config | 3 parameters in an external app | Full TNA Settings (section 5) |
| Platform | v15 only, depends on `hns_common` | v16 first, then v15; no client-app dependency; runtime custom fields; roles; tests; marketplace packaging |

**What carries over from avanti (logic reused, rewritten generically):** the SO "create plans" dialog and duplicate guard, the template-change-preserving-progress algorithm, the delivery-date guard (now the overflow policy), SO cancel guard and bulk-cancel, bulk status update dialog, existing-BOM auto-complete (now `auto_complete_if_exists`), RAG grid colouring, the ownership "fail loudly when an owner is missing" check, and the commented-out working-day calculation (re-enabled behind a setting).

---

## 7. Technical architecture

- **App:** package `tna_planner`, title "TNA Planner", module "TNA Planner", `required_apps = ["erpnext"]`, `pyproject.toml` (flit), license to be confirmed (section 10).
- **Code layout**
  ```
  tna_planner/
    tna_planner/doctype/…             # doctypes in 3.2
    scheduling/engine.py              # pure functions: forward/backward, deps, CPM, calendars (unit-tested)
    integrations/linking.py           # one generic handler for every linked doctype
    integrations/reference.py         # plan creation from any reference doctype
    integrations/handlers/*.py        # per-doctype reference resolvers (PO→SO, PR→PO→SO …)
    notifications/                    # scheduler jobs, digest, escalation
    setup/custom_fields.py            # runtime custom fields per enabled linked doctype
    setup/presets/*.json              # industry packs
    report/                           # TNA Matrix, Delay Analysis, Owner Performance, Lead Time, Plans at Risk
    page/tna_setup/                   # setup wizard
    public/js/…                       # one shared linked-doctype client script + gantt component
  ```
- **One generic `doc_events["*"]` handler** with a cached lookup of enabled linked doctypes, replacing 7 near-identical modules (avanti issue #12). It exits immediately for doctypes that are not enabled.
- **Extension hooks for other apps:**
  `tna_reference_doctypes`, `tna_completion_handlers`, `tna_reference_resolvers`, `tna_responsibility_resolvers`, `tna_notification_channels`, plus events `on_tna_activity_status_change` and `on_tna_plan_health_change`.
- **Whitelisted REST API** for create plan, update activity, bulk update, get plan matrix, with permission checks on every one.
- **Performance:** denormalised fields on TNA Plan Activity, DB indexes on (`tna_plan`), (`owner_user`, `status`), (`reference_doctype`, `reference_name`), (`planned_end`, `status`); health recalculation runs in background jobs for bulk events; nightly job refreshes health for open plans.
- **Quality:** unit tests for the scheduling engine (forward, backward, deps, holidays, compression), integration tests for SO → plan → PO → completion, CI on GitHub Actions against v16 (and v15 later), `pre-commit` (ruff, eslint, prettier), semantic versioning, CHANGELOG.
- **Marketplace readiness:** README with screenshots/GIFs, user docs, translations (`.po`), clean uninstall (remove custom fields), patches for upgrades, no client-specific code.
- **v16 → v15 backport:** avoid v16-only APIs where a v15-compatible one exists; keep any differences in a small `compat.py`; maintain `version-15` branch after v16 is stable.

### Name mapping (avanti → generic), for a possible future Avanti migration

| avanti_tna | TNA Planner |
|---|---|
| TNA Task | TNA Activity |
| TNA Template / TNA Template Item | TNA Template / TNA Template Activity |
| TNA Ownership / TNA Ownership Item | TNA Responsibility Rule / TNA Responsibility Rule Item |
| TNA Planner | TNA Plan |
| TNA Planner Item + ERPNext Task | TNA Plan Activity |
| TNA Action History | TNA Activity Log |
| HNS QC Template / Details | TNA Checklist Template / Item |
| QC Checklist | TNA Activity Checklist |
| HNS TNA Master | (dropped: standard dimensions) |
| `hns_common` parameters | TNA Settings |
| Doc custom fields `tna_planner`, `task` | `tna_plan`, `tna_plan_activity` (runtime-created) |

---

## 8. Delivery phases

| Phase | Scope | Outcome |
|---|---|---|
| **0. Foundation** | v16 bench, app scaffold on `version-16`, CI, roles, TNA Settings, masters (Activity Group, Activity, Template Category, Delay Reason, Checklist Template) | Installable skeleton |
| **1. Plan & schedule (MVP core)** | Template + Template Activity with dependencies, scheduling engine (forward/backward, working days, overflow policies), TNA Plan + Plan Activity, Responsibility Rules, manual plan, create from Sales Order (dialog, granularity, duplicate guard), ToDo assignment, Gantt on plan | Plans can be made and assigned |
| **2. Execute & track** | Generic linked-doctype engine (auto + manual link, qty basis, doc dates, reverse on cancel), runtime custom fields, approvals, checklist, QI, predecessor checks, back-date rules, delay reasons, Activity Log, bulk update, My Activities, SO cancel/date-change handling | Plans progress from real ERPNext transactions |
| **3. Control & visibility** | Baseline, revisions, successor shift, forecast & RAG health, notifications/escalation/digest, workspace + number cards, TNA Matrix, Delay Analysis, Owner Performance, Lead-Time, Plans at Risk, print format | **v1.0 marketplace release** |
| **4. Presets & polish** | Setup wizard, industry preset packs, template rules, change-template on live plan, other reference doctypes (Quotation, Project, Work Order, PO, Item), docs, screenshots, translations | Marketplace listing |
| **5. Backport** | `version-15` branch, compat fixes, CI matrix | v15 release |
| **6. Later** | Customer & supplier portals, capacity-aware durations, Project/Task mirroring, WhatsApp channel | v1.x roadmap |

---

## 9. Acceptance criteria for v1.0 (summary)

1. Load the Apparel preset, submit an SO with 3 lines, create plans per line in one dialog; owners resolve from Responsibility Rules; dates are backward-scheduled from line delivery dates, skipping holidays.
2. A template that overflows the delivery date follows the configured policy (block / warn / compress / at-risk).
3. Submitting a PO whose item belongs to the "Fabric" group (linked to the SO line) moves the "Fabric PO" activity to In Progress or Completed by qty, with the PO date as the actual date and no manual linking. Cancelling the PO reverts it.
4. Rejecting a sample approval opens round 2 and shifts successors according to the setting.
5. An overdue activity sends reminders and escalates to the owner's manager after the configured days.
6. TNA Matrix shows all open plans with RAG cells; Delay Analysis groups delay by reason category.
7. Every behaviour in section 5 changes system behaviour without code changes.
8. Install → use → uninstall leaves no orphan custom fields; all tests pass in CI on v16.

---

## 10. Decisions (approved)

| # | Decision |
|---|---|
| 1 | App name **TNA Planner**, Python package `tna_planner`, in the `tna_management` repo |
| 2 | Activities live in the standalone **TNA Plan Activity** doctype; ERPNext Project/Task mirroring is an option in settings |
| 3 | Free community app, **MIT** licence |
| 4 | Developed and tested on the v16 bench (`frappe_16`, Frappe 16.30 / ERPNext 16.31, Python 3.14) |
| 5 | `main` carries the v16 code; `version-16` is kept in step with it; `version-15` follows later |
| 6 | Presets for v1.0: Apparel, Home Textiles & Hard Goods, Engineering MTO |

---

## 11. Build status (v1.0 on `main` / `version-16`)

### Built

- **23 doctypes** as designed in 3.2 (TNA Settings with its three tables; masters; template and rules; TNA Plan; standalone TNA Plan Activity with linked documents, checklist and approval rounds; Activity Log; Plan Revision).
- **Scheduling engine** (`tna_planner/scheduling/engine.py`, pure Python, unit-tested): forward and backward, FS/SS/FF/SF with lags, offsets, working days from a Holiday List, critical path and float, compression, forecast from progress, loop detection.
- **Plan lifecycle** (`plan_service.py`): build from template, template and responsibility rules, overflow and past-start policies, activation with baseline, health/RAG and forecast refresh, suggest/auto successor shift, re-plan from forecast or target, change template keeping progress, edit schedule, target date and quantity changes, hold/resume/cancel, revisions with snapshots.
- **Plan sources**: Create TNA Plans dialog on any configured source (Sales Order by default), granularity per line / item template / item group / document, packed items, duplicate guard, auto-create or prompt on submit, cancel guard or auto-cancel, date and quantity change handling.
- **Progress from documents** (`integrations/linking.py`): one generic handler for any configured doctype; auto-linking through ERPNext references (SO line, PO line, MR line, Work Order, Delivery Note, Quality Inspection reference); manual link fields created at runtime only on enabled doctypes; match conditions; first-document or quantity completion; document dates as actuals; reversal on cancel; failures never block the user's transaction.
- **Execution rules**: predecessor enforcement, back-dating limits, delay reason when late, remarks/attachment rules, skip rules, checklists, approval rounds, owner-only updates, reopen for planners.
- **Assignments**: ToDo at activation or just in time; reassignment on owner change; optional ERPNext Project/Task mirror.
- **Notifications**: due-soon, overdue with repeat interval, escalation ladder (plan owner, owner's manager, escalation user, role, user), daily digest at a set hour; system notification and/or email.
- **Desk**: plan form with summary strip, schedule table and Gantt; activity form actions; list views with health indicators, My Activities / Overdue filters and bulk update; calendar and Gantt views of activities; template preview; preset loader in settings.
- **Reports**: TNA Matrix, Delay Analysis (with chart), Owner Performance, Activity Lead Time, Plans at Risk.
- **Workspace** with shortcuts, 5 number cards, 3 charts; v16 workspace sidebar.
- **Presets**: Apparel (new style 90 days, repeat 45 days), Home Textiles & Hard Goods (75 / 90 days), Engineering MTO (60 days).
- **Extension hook** `tna_completion_handlers` for other apps.
- **Tests**: 7 engine unit tests and 12 end-to-end tests (SO → plans → PO auto-completion and reversal, approvals, checklists, skip rules, delay reasons, cancel guard, target change, template change, forecast, manual plan, reports). CI workflow for GitHub Actions.

### Not yet built (follow-ups)

| Item | Plan section | Note |
|---|---|---|
| Setup wizard page | 4.1 | Presets load from a dialog in TNA Settings instead |
| Print format for customers | 4.7 | |
| More presets (Footwear, Pharma CMO, Food private label, Electronics EMS) | 1, 4.1 | Same JSON format as the existing three |
| Plans following a source document's Close / On Hold | 4.5 | ERPNext changes those statuses without a document event |
| Customer and supplier portals, capacity-aware durations, WhatsApp channel | 4.9 | Later phases |
| Translations (`.po`) and marketplace screenshots | 7 | Before marketplace listing |
| v15 backport | 8 | `version-15` branch |
