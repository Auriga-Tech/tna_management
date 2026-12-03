<p align="center">
  <img src="tna_management/public/images/tna-management.svg" alt="TNA Management icon" width="96" height="96">
</p>

<h1 align="center">TNA Management</h1>

<p align="center"><b>Time & Action planning and tracking for manufacturing on ERPNext.</b></p>

A Time & Action (T&A / TNA) plan lists every critical step between order confirmation and dispatch, gives each one a planned window worked out from the order or delivery date, an owner, and a way to prove it is done. TNA Management tracks plan against actual so delays surface early enough to protect the delivery date.

It is built for make-to-order, engineer-to-order and private-label manufacturing: apparel and textiles, home furnishing and hard goods, footwear, engineering, pharma and food contract manufacturing, electronics, packaging. Nothing industry-specific is hard-coded; industry packs are optional starting points you load and edit.

> **This is the `version-16` branch**, for **Frappe / ERPNext v16**. `main` carries the same code. A v15 release will follow on `version-15`.

📘 **[User Manual](manual/TNA_Management_User_Manual.docx)** (Word): set-up, every choice explained, daily use, troubleshooting.

---

## Compatibility

| Branch | Frappe | ERPNext | Python | Node | Status |
|---|---|---|---|---|---|
| `version-16` / `main` | v16 | v16 | 3.14 | 24 | Released (1.0) |
| `version-15` | v15 | v15 | 3.11+ | 18+ | Planned |

Requires ERPNext (`required_apps = ["erpnext"]`). MariaDB is the tested database.

---

## Features

**Planning**
- Activity library with groups, milestones, mandatory flags and a completion rule per activity: manual, linked ERPNext document, checklist, approval rounds, or a custom handler from another app.
- Templates with dependencies (`2`, `3SS+1`, `4FF-2`), lags, offsets, and durations that can scale with order quantity. Preview any template against a date before using it.
- Scheduling backward from the delivery date or forward from the order date, on working days from a Holiday List, with critical path and float.
- Policies for plans that do not fit: block, warn, compress, or accept as at risk; and for backward plans that would start in the past.
- Template Rules pick the template automatically (item group, customer, quantity, lead time, any field); Responsibility Rules assign owners per activity on any combination of fields.

**From your orders**
- *TNA › Create Plans* on a Sales Order, or on any document set up as a plan source: one plan per line, per item template (colours and sizes together), per item group, or per document. Optional automatic creation on submit.
- Duplicate protection, a cancel guard on the source, and configurable handling of delivery date and quantity changes.

**Execution**
- Activities move forward on their own from Material Requests, Purchase Orders, Purchase Receipts, BOMs, Work Orders, Quality Inspections, Delivery Notes and Sales Invoices (and any other doctype you enable). The plan is found through ERPNext's own references (PO line → Sales Order line, and so on), so users do not need to pick it. Actual dates come from the document's date; cancelling the document reverses its effect; a TNA problem never blocks the user's transaction.
- First-document or quantity-based completion; match conditions such as `item.item_group == "Fabric"`.
- Approval rounds, checklists, attachment and remarks rules, predecessor enforcement, back-dating limits, skip with reason, delay reasons with a responsibility category.
- Assignments to owners at activation or just in time when predecessors finish; optional mirror to ERPNext Project / Task.

**Control and visibility**
- Baseline frozen at activation; forecast and RAG health on every update and nightly; suggested or automatic re-planning when something slips; revision history with reasons and snapshots; an immutable activity log.
- Reminders before due, overdue reminders, an escalation ladder (plan owner, the owner's manager, an escalation user, a role or a user) and a daily digest, by system notification and/or email.
- Plan form with summary strip, schedule table and Gantt; calendar, Gantt and Kanban views of activities; workspace with number cards and charts.
- Reports: **TNA Matrix**, **Plans at Risk**, **Delay Analysis**, **Owner Performance**, **Activity Lead Time**.

**Industry presets**: Apparel & Garments (new style 90 days, repeat 45 days), Home Textiles & Hard Goods (75 / 90 days), Engineering Make-to-Order (60 days).

---

## Installation

```bash
cd ~/frappe-bench
bench get-app https://github.com/Auriga-Tech/tna_management.git --branch version-16
bench --site your-site install-app tna_management
bench --site your-site migrate
bench build --app tna_management
```

Make sure the scheduler is enabled and workers are running, so reminders, escalation and the nightly health refresh run:

```bash
bench --site your-site enable-scheduler
```

### Quick start

1. Open **TNA Settings** and click **Load Industry Preset**, or create your own activities and templates.
2. Check **Plan Sources** (Sales Order is set up) and **Progress From Documents** (which transactions move activities forward). Save and reload the page.
3. Create a **TNA Responsibility Rule** that names an owner for each activity.
4. Give users the roles **TNA Manager**, **TNA Planner**, **TNA Activity Owner** or **TNA Viewer**.
5. Submit a Sales Order and click **TNA › Create Plans**.

The [User Manual](manual/TNA_Management_User_Manual.docx) walks through each step.

### Uninstall

```bash
bench --site your-site uninstall-app tna_management
```

The TNA fields added to ERPNext documents are removed.

---

## Upgrading

```bash
cd apps/tna_management && git pull && cd ../.. && bench --site your-site migrate && bench build --app tna_management
```

Settings, templates and rules you changed are never overwritten by an upgrade or by loading a preset again.

---

## Project layout

```
tna_management/
├── scheduling/engine.py      Scheduling engine (pure Python): dependencies, calendars, CPM, compression, forecast
├── scheduling/planner.py     Calendars from Holiday Lists; engine input from templates and plans
├── plan_service.py           Plan lifecycle: build, activate, health/forecast refresh, re-plan, template change, cancel
├── rules.py                  Template Rule and Responsibility Rule matching
├── assignments.py            ToDo assignments (at activation or just in time)
├── notifications.py          Reminders, escalation, digest, event notifications
├── integrations/
│   ├── reference.py          Plans from source documents (Sales Order or any configured doctype)
│   ├── linking.py            Progress from ERPNext transactions
│   └── erpnext_mirror.py     Optional Project / Task mirror
├── events.py                 Single doc_events entry point
├── permissions.py            Owner-only updates, plan visibility
├── setup/                    Install defaults, runtime custom fields, industry presets (setup/presets/*.json)
├── tna_management/doctype/      23 doctypes
├── tna_management/report/       5 script reports
└── tests/                    Engine unit tests and end-to-end tests
manual/                       User manual (Word document)
```

---

## Extending

Other apps can complete activities with their own logic. Set the activity's Completion Mode to *Custom Handler* and register the method:

```python
# hooks.py of your app
tna_completion_handlers = ["my_app.tna.check_activity"]

# my_app/tna.py
def check_activity(activity):
    """activity: a TNA Plan Activity document.
    Return None, or a dict with any of: status, actual_start, actual_end, progress, remarks."""
    ...
```

Handlers run daily and when a user clicks **Check Now** on the activity.

Any submittable doctype can be added as a plan source or as a document that progresses activities from **TNA Settings**, without code.

---

## Development

```bash
# run the tests (needs a site with allow_tests enabled)
bench --site test-site set-config allow_tests true
bench --site test-site run-tests --app tna_management --test-category all

# lint and format
pre-commit install
pre-commit run --all-files
```

CI runs the test suite on GitHub Actions against Frappe and ERPNext `version-16` (`.github/workflows/ci.yml`).

Run the tests on a site without other apps that change Sales Order validation; otherwise the test Sales Orders may be rejected.

---

## Contributing

Issues and pull requests are welcome. Please branch from `version-16`, add tests for behaviour changes, and run `pre-commit` before opening a PR.

## Support

Questions, bug reports and feature requests: open a GitHub issue, or email **ronak@aurigait.com**.

## Privacy policy and terms

- Privacy policy: https://aurigait.com/
- Terms of use: https://aurigait.com/

TNA Management runs inside your own Frappe site and sends no data to Auriga IT or any third party. The only messages it sends are reminder emails from your site to your own users, through your site's email account. These links will move to dedicated pages.

## License

MIT. See [license.txt](license.txt).
