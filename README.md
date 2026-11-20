# TNA Planner

**Time & Action planning and tracking for manufacturing on ERPNext.**

A Time & Action (T&A / TNA) plan lists every critical step between order confirmation and dispatch, gives each one a planned window worked out from the order or delivery date, an owner, and a way to prove it is done. TNA Planner tracks plan against actual so delays surface early enough to protect the delivery date.

It is built for make-to-order, engineer-to-order and private-label manufacturing: apparel and textiles, home furnishing and hard goods, footwear, engineering, pharma and food contract manufacturing, electronics, packaging. Nothing industry-specific is hard-coded; industry packs are optional starting points you load and edit.

Compatible with **Frappe / ERPNext v16** (`main`, `version-16`). A v15 release will follow on `version-15`.

## Features

**Planning**
- Activity library with groups, milestones, mandatory flags and a completion rule per activity: manual, linked ERPNext document, checklist, approval rounds, or a custom handler from another app.
- Templates with dependencies (`2`, `3SS+1`, `4FF-2`), lags, offsets, and durations that can scale with order quantity.
- Scheduling backward from the delivery date or forward from the order date, on working days from a Holiday List, with critical path and float.
- Policies for plans that do not fit: block, warn, compress, or accept as at risk; and for backward plans that would start in the past.
- Template Rules pick the template automatically (by item group, customer, quantity, lead time, any field); Responsibility Rules assign owners per activity on any combination of fields.

**From your orders**
- *Create TNA Plans* on a Sales Order (or any document set up as a plan source): one plan per line, per item template (colours/sizes together), per item group, or per document. Optional automatic creation on submit.
- Duplicate protection, cancel guard on the source, and configurable handling of delivery date and quantity changes.

**Execution**
- Activities move forward on their own from Material Requests, Purchase Orders, Purchase Receipts, BOMs, Work Orders, Quality Inspections, Delivery Notes, Sales Invoices and more. The plan is found through ERPNext's own references (PO line → Sales Order line, and so on), so users do not need to pick it. Actual dates come from the document's date; cancelling the document reverses its effect.
- First-document or quantity-based completion; match conditions such as `item.item_group == "Fabric"`.
- Approval rounds (send, approve, reject, next round), checklists, attachments and remarks rules, predecessor enforcement, back-dating limits, skip with reason, delay reasons with responsibility category.
- Assignments to owners at activation or just in time when predecessors finish; optional mirror to ERPNext Project / Task.

**Control and visibility**
- Baseline frozen at activation; forecast and RAG health on every update; suggested or automatic re-planning of later activities when something slips; revision history with reasons.
- Reminders before due, overdue reminders, an escalation ladder (plan owner, the owner's manager, a role or a user) and a daily digest.
- Plan form with schedule table and Gantt; calendar, Gantt and Kanban views of activities; workspace with number cards.
- Reports: TNA Matrix, Delay Analysis, Owner Performance, Activity Lead Time, Plans at Risk.

## Installation

```bash
bench get-app https://github.com/Auriga-Tech/tna_management.git --branch main
bench --site your-site install-app tna_planner
```

Then open **TNA Settings**:
1. *Industry Presets*: load a pack (Apparel, Home Textiles & Hard Goods, Engineering MTO) or build your own activities and templates.
2. *Plan Sources*: Sales Order is set up; add others if you plan from them.
3. *Progress From Documents*: choose which transactions move activities forward. Enabling one adds a small TNA section to that document.
4. Add **TNA Responsibility Rules** to say who owns each activity.

Give users the roles **TNA Manager**, **TNA Planner**, **TNA Activity Owner** or **TNA Viewer**.

## Extending

Other apps can complete activities with their own logic:

```python
# hooks.py of your app
tna_completion_handlers = ["my_app.tna.check_activity"]

# my_app/tna.py
def check_activity(activity):
    # return None, or any of: status, actual_start, actual_end, progress, remarks
    ...
```

## License

MIT
