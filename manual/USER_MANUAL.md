# TNA Planner User Manual

**Version:** 1.0 (Frappe / ERPNext v16)
**Audience:** administrators, merchandisers and planners, activity owners, managers

---

## Contents

1. [What TNA Planner does](#1-what-tna-planner-does)
2. [Key terms](#2-key-terms)
3. [Roles and who does what](#3-roles-and-who-does-what)
4. [First-time setup](#4-first-time-setup)
5. [Masters](#5-masters)
6. [TNA Templates](#6-tna-templates)
7. [Rules: choosing templates and owners automatically](#7-rules-choosing-templates-and-owners-automatically)
8. [Creating plans](#8-creating-plans)
9. [The TNA Plan form](#9-the-tna-plan-form)
10. [Working on activities](#10-working-on-activities)
11. [Automatic progress from ERPNext documents](#11-automatic-progress-from-erpnext-documents)
12. [Health, forecast and re-planning](#12-health-forecast-and-re-planning)
13. [Notifications and escalation](#13-notifications-and-escalation)
14. [Reports and the workspace](#14-reports-and-the-workspace)
15. [TNA Settings reference](#15-tna-settings-reference)
16. [Troubleshooting and FAQ](#16-troubleshooting-and-faq)

---

## 1. What TNA Planner does

A **Time & Action (TNA) plan** lists every critical step between order confirmation and dispatch, for example sample approvals, material purchase, production, inspection and shipment. Each step gets a planned start and end date, an owner, and a rule for when it counts as done.

TNA Planner:

- builds that plan for you from a **template**, working back from the delivery date or forward from the order date;
- assigns each activity to the right person;
- moves activities forward on its own when the matching ERPNext document is created (a Purchase Order, a Purchase Receipt, a Quality Inspection and so on);
- compares planned dates with actual dates, forecasts the finish, and flags plans that are slipping while there is still time to act;
- reminds owners and escalates overdue work;
- reports on delays, owners and lead times so templates improve over time.

It is not tied to one industry. Apparel, home textiles, hard goods, engineering, pharma, food, electronics and packaging all follow the same pattern, and industry starting points are loaded as optional **presets**.

---

## 2. Key terms

| Term | Meaning |
|---|---|
| **Activity** | One step in the plan, such as *Fabric Purchase Order* or *PP Sample Approval*. Defined once in **TNA Activity** and reused in many templates. |
| **Activity Group** | A heading for activities: Sampling, Sourcing, Production, Quality… |
| **Template** | An ordered list of activities with durations and dependencies. A plan is created from a template. |
| **Plan** | One TNA plan for one order line (or item, or whole order). Created from a template. |
| **Plan Activity** | One activity inside a plan, with its own dates, owner, status and health. |
| **Plan Source** | The document a plan is created from. Sales Order by default. |
| **Target date** | The date the plan must finish by, usually the delivery or ex-factory date. |
| **Baseline** | The planned dates frozen when the plan is activated. Used to measure slippage. |
| **Forecast** | Where each activity is now expected to start and finish, given what has actually happened. |
| **Health** | On Track, At Risk or Delayed (or Completed On Time / Completed Late). Shown as green, amber or red. |
| **Critical path** | The chain of activities with no spare time. A delay on any of them moves the finish date. Marked with a red dot ●. |
| **Float** | How many days an activity can slip before it delays the plan. |
| **Milestone** | A key checkpoint, marked ◆. |

---

## 3. Roles and who does what

Give each user one of these roles (in **User › Roles**):

| Role | Can do |
|---|---|
| **TNA Manager** | Everything: settings, templates, rules, all plans. Can override locks, back-date freely and reopen anything. |
| **TNA Planner** | Create, activate, re-plan and cancel plans. Update any activity. Reopen finished activities. |
| **TNA Activity Owner** | See plans they work on. Update **their own** activities (when *Only Owners Update Their Activities* is on). |
| **TNA Viewer** | Read-only access to plans, activities and reports. |

A typical setup:

- the merchandiser or planner is a **TNA Planner**;
- purchase, production, quality and logistics staff are **TNA Activity Owners**;
- department heads are **TNA Managers** or **TNA Viewers**.

Users who create plans from Sales Orders also need their normal ERPNext Sales roles.

---

## 4. First-time setup

Work through this checklist once. It takes about 30 minutes.

### Step 1: Open TNA Settings

Go to **TNA Planner › Settings** (or search *TNA Settings*). The defaults suit most companies; section 15 explains every field.

Check at least:

- **Default Company**
- **Holiday List** (Scheduling tab). Leave it blank to use the company's default Holiday List. Without one, every day counts as a working day.
- **Default Scheduling Direction**: *Backward* (work back from the delivery date) is normal for export orders.

### Step 2: Load an industry preset (optional)

In TNA Settings, click **Load Industry Preset** and pick one:

| Preset | Templates it adds |
|---|---|
| Apparel & Garments | *Apparel - New Style (90 Days)*, *Apparel - Repeat Order (45 Days)* |
| Home Textiles & Hard Goods | *Home Textiles (75 Days)*, *Hard Goods (90 Days)* |
| Engineering Make-to-Order | *Engineering MTO (60 Days)* |

A preset adds activity groups, activities, checklists and templates. You can then rename, delete or change anything. Loading a preset twice does nothing new, and it never overwrites records you already have.

### Step 3: Check the plan sources

On the **General** tab, the **Plan Sources** table lists the documents a plan can be created from. Sales Order is set up already. Check:

- **Plan Per**: one plan per *Line*, per *Item Template* (all colours and sizes of a style in one plan), per *Item Group*, or per *Document*.
- **Create Mode**: *Manual* (a button on the Sales Order), *Auto On Submit*, or *Prompt On Submit* (the dialog opens after submitting).

### Step 4: Choose which documents move activities forward

The **Progress From Documents** table lists the ERPNext transactions that can complete activities: Material Request, Purchase Order, Purchase Receipt, BOM, Work Order, Quality Inspection, Delivery Note and Sales Invoice are enabled. Job Card, Stock Entry, Production Plan and Supplier Quotation are listed but switched off.

Enabling a row adds a small collapsible **TNA** section to that document (and its lines) so users can link it to a plan by hand if needed. Disabling a row hides it again.

After saving TNA Settings, **reload the browser page** so the new buttons and fields appear.

### Step 5: Say who owns each activity

Create at least one **TNA Responsibility Rule** (section 7.2). A rule with no conditions applies to every plan, which is a good start.

### Step 6: Give users their roles

See section 3.

### Step 7: Try it

Submit a Sales Order, then click **TNA › Create Plans** on it (section 8.1).

---

## 5. Masters

All masters are under **TNA Planner › Setup** and **Masters** in the workspace.

### 5.1 TNA Activity Group

A heading for activities, with a **Sequence** (used to order columns in reports) and a **Colour**. Nine groups are created at install, in this order: Order & Planning, Design & Sampling, Sourcing, Material Receiving, Pre-Production, Production, Quality, Packing & Shipping, Commercial. Rename, add or disable groups to suit your process.

### 5.2 TNA Activity

The library of steps. Each activity is defined once and reused by any number of templates.

| Field | What it does |
|---|---|
| **Activity Name** | Shown everywhere. Can be renamed later. |
| **Activity Group** | For grouping and reports. |
| **Default Duration (Days)** | Suggested when the activity is added to a template. |
| **Default Owner Role** | Recorded on the plan activity when no owner rule sets one. |
| **Mandatory** | Mandatory activities cannot be skipped. |
| **Milestone** | Marked ◆ on the schedule. |
| **Always Show In Matrix** | Keeps it visible in the TNA Matrix report. |
| **Visible To Customer** | Reserved for the customer portal (future). |
| **Completion Mode** | How the activity is finished; see below. |
| **Attachment Required On Completion** | A file must be attached before it can be completed. |
| **Remarks Required On Completion** | Remarks must be filled before it can be completed. |

**Completion modes**

| Mode | The activity is completed… |
|---|---|
| **Manual** | by its owner clicking **Complete**. |
| **Linked Document** | automatically, when a matching ERPNext document is submitted (or saved). See section 11. |
| **Checklist** | when every mandatory check in its checklist is ticked, then Complete. |
| **Approval** | only by an approver clicking **Approve**. Supports several rounds. |
| **Custom Handler** | by code in another app (for developers; see the README). |

For **Linked Document** you also set:

- **Linked DocType**: e.g. *Purchase Order*.
- **Match Condition** (optional): a short Python expression that must be true for the document line. You can use `doc` (the document), `row` (the line) and `item` (the line's Item). Examples:
  - `"fabric" in (item.item_group or "").lower()`: only lines whose item group contains "fabric".
  - `item.item_group in ("Trims", "Accessories")`
  - `doc.inspection_type == "Incoming" and doc.status == "Accepted"`: for Quality Inspection.
- **Completes When**: *First Document* (any matching document completes it) or *Quantity* (it completes when the documents' total quantity reaches the **Quantity Threshold** % of the plan quantity; progress % is shown on the way).
- **Complete At Plan Creation If A Matching Document Exists**: e.g. a *Bill of Materials* activity is marked done straight away if the item already has a default BOM.

For **Approval** you set the **Approver Role** (who can approve) and the **Maximum Approval Rounds** (only a warning when exceeded).

### 5.3 TNA Checklist Template

A named list of checks, each marked **Mandatory** or not. Link it to an activity (**Checklist** field) and the checks are copied into every plan activity created from it.

### 5.4 TNA Delay Reason

The reasons owners pick when work finishes late. Each has a **Responsibility**: *Internal*, *Customer*, *Supplier* or *External*. The Delay Analysis report groups by these, which shows how much delay is in your control. Fourteen common reasons are created at install.

### 5.5 TNA Template Category

A free label for templates (Apparel, Home Furnishing, Engineering…). Used for filtering.

---

## 6. TNA Templates

A template is the standard schedule for a type of order. Open **TNA Template › New**.

### 6.1 Header

| Field | Notes |
|---|---|
| **Template Name**, **Category**, **Company** | Company blank = all companies. |
| **Default Template** | Used when nothing else picks a template. One default per company. |
| **Version** | Goes up automatically when you change activities after the template has been used. Plans record the version they were built from. |
| **Scheduling Direction**, **Day Mode**, **Holiday List**, **Buffer Days** | Leave blank to use TNA Settings. |
| **Lead Time (Days)** | Calculated: the length of the critical path. |

### 6.2 Activities table

| Column | Meaning |
|---|---|
| **Seq** | A unique number for the row. Used by predecessors. |
| **Activity** | From the TNA Activity list. |
| **Days** | Duration. 0 is allowed for a milestone. |
| **Predecessors** | Which rows must happen first, see 6.3. |
| **Offset** | Days after the plan start. Used for activities without predecessors (or as an earliest start). |
| **Owner Role** | Optional; overrides the activity's default owner role. |

Open a row for more options:

- **Can Be Compressed**: whether this activity may be shortened when a plan has to fit a tight target (see *When The Plan Ends After The Target* in settings).
- **Remind Before Due (Days)**: overrides the general reminder for this activity.
- **Duration Basis**: *Fixed*, or *Per Quantity* with **Quantity Per Day**, **Minimum Days** and **Maximum Days**. Example: sewing at 800 pcs/day for 3,000 pcs = 4 days, kept between 5 and 30 days → 5 days.

### 6.3 Writing predecessors

Write the **Seq** numbers of the rows that come first, separated by commas.

| You write | It means |
|---|---|
| `2` | Start after row 2 **finishes** (Finish-to-Start). |
| `2, 3` | Start after both 2 and 3 finish. |
| `2+3` | Start 3 days after row 2 finishes. |
| `2-1` | Start 1 day before row 2 finishes (overlap). |
| `3SS` | Start when row 3 **starts** (Start-to-Start). |
| `3SS+2` | Start 2 days after row 3 starts. |
| `4FF` | **Finish** when row 4 finishes (Finish-to-Finish). |
| `4FF+3` | Finish 3 days after row 4 finishes. |
| `5SF` | Finish when row 5 starts (rare). |

Saving the template checks that every number exists and that the dependencies do not loop.

### 6.4 Preview Schedule

On a saved template, click **Preview Schedule**, enter a target date (backward) or start date (forward) and, optionally, an order quantity. You see every activity's dates, its float, and the critical path (●), without creating anything.

### 6.5 Days and holidays

- With **Day Mode = Working Days**, durations, offsets and lags count only working days of the Holiday List (from the plan, the template, TNA Settings or the company, in that order). Activities never start or end on a holiday.
- With **Calendar Days**, every day counts.
- **Duration Includes Start Day** (settings, on by default): a 1-day activity starts and ends on the same day; the next activity starts the following day.

---

## 7. Rules: choosing templates and owners automatically

Both kinds of rule use **conditions**: a field and the value(s) it must have. All conditions must match. If several rules match, the one with **more conditions** wins; on a tie, the higher **Priority** wins.

**Which fields can a condition use?**

- Any field of the plan: `company`, `party`, `item_code`, `item_group`, `qty`, `reference_doctype`, `department`…
- Any field of the source document or its line: `customer`, `order_type`, `territory`, `delivery_date`, a custom field such as `custom_merchant`…
- Linked records with a dot: `item.item_group`, `item.brand`, `party.customer_group`, `customer.territory`, or `<any link field>.<field>`.
- `customer_group`, `territory` (customers) and `supplier_group` (suppliers) work directly.

A value may list alternatives: `Fabric, Trims` matches either. Matching ignores upper/lower case.

### 7.1 TNA Template Rule

Picks the template when a plan is created and no template was chosen by hand (and to suggest templates in the Create Plans dialog).

| Field | Notes |
|---|---|
| **TNA Template** | The template to use. |
| **Priority** | Tie-breaker. |
| **Only For** | Restrict to one plan source (e.g. Sales Order). |
| **Company** | Restrict to one company. |
| **Conditions** | As above. |
| **Minimum / Maximum Quantity** | Order quantity range. |
| **Minimum / Maximum Lead Time (Days)** | Days between order date and target date. Useful to pick a fast-track template for short lead times. |

Example: *Home textiles, rush orders*: condition `item.item_group = Bed Linen`, Maximum Lead Time 50 → template *Home Textiles (45 Days)*.

If no rule matches, the plan source's **Default Template** (settings) is used, then the template marked **Default Template**.

### 7.2 TNA Responsibility Rule

Says who owns each activity.

| Field | Notes |
|---|---|
| **Priority**, **Company**, **Conditions** | As above. No conditions = applies to every plan. |
| **Activity Owners** table | One row per activity: **Owner** (user), **Backup** (can also update it and gets overdue reminders), **Escalate To** (used by escalation levels set to *Escalation User*), **Owner Role**. |

Examples:

- *Default owners*: no conditions, priority 0, an owner for every activity.
- *Home textiles team*: condition `item.item_group = Home Textiles`, owners for the activities that differ. (Activities missing from the winning rule follow the **When No Owner Is Found** setting, so put every activity in each rule you use.)
- *Customer X*: condition `party = Customer X`, a dedicated merchandiser for the approval activities.

The rule chosen is shown on the plan (**Responsibility Rule** field) and can be changed before the plan is created.

---

## 8. Creating plans

### 8.1 From a Sales Order

1. Submit the Sales Order.
2. Click **TNA › Create Plans**.
3. The dialog lists one row per line (or per item template / item group, depending on **Plan Per**). Each row shows the quantity and target date, and a suggested template from your Template Rules.
4. Pick or change the template for each row you want to plan. Rows left blank are skipped.
5. Leave **Activate now** ticked to freeze the baseline and assign owners straight away, or untick it to review the plans as drafts first.
6. Click **Create**.

Each plan takes from the Sales Order: company, customer, customer PO number, item, quantity, UOM, order date and delivery date (line delivery date first, then the order's).

Other buttons under **TNA** on a submitted Sales Order:

- **View Plans (n)**: the plans of this order.
- **Cancel Plans**: cancels all open plans of the order, with a reason.

A banner on the Sales Order shows how many of its plans are delayed or at risk.

**Duplicates:** a line that already has a plan is skipped (it does not appear in the dialog). Cancelled plans do not count.

**Packed items:** if *Include Packed Items* is ticked for the plan source, the components of product bundles are offered as separate lines.

**Automatic creation:** with Create Mode *Auto On Submit*, plans are created and activated for every line when the Sales Order is submitted, using Template Rules or the default template. With *Prompt On Submit*, the dialog opens right after submitting.

### 8.2 Manually

Use this for sampling, new product development, or orders that are not in ERPNext yet.

1. **TNA Plan › New**.
2. Choose the **TNA Template**, and fill in what you know: item, quantity, party, **Start Date** (forward) and/or **Target Date** (backward).
3. Save. The activities are generated and scheduled; the plan stays in **Draft**.
4. Review, then click **Activate**.

If the direction is Backward but there is no Target Date, the plan is scheduled forward from the start date.

### 8.3 What happens at creation

1. The template is chosen (by hand, Template Rule or default).
2. The Responsibility Rule is chosen and owners are set.
3. Activities are scheduled. If a backward plan would need to start in the past, or a forward plan ends after the target, the policies in TNA Settings apply (block, warn, compress, shift to today, or allow and mark at risk).
4. Activities whose document already exists are completed (e.g. an existing BOM).
5. The plan is saved as **Draft**, or activated straight away.

---

## 9. The TNA Plan form

### 9.1 Plan tab

The top shows title, status, health, company, plan owner, template and responsibility rule.

The **Activities** section shows:

- **Summary strip**: Target, Planned End, Projected End, Slack (target minus projected end; negative = late), Progress %, Done (completed / total).
- **Table view**: one row per activity. The coloured left edge is its health. Columns: planned dates, actual dates, forecast end (red when it is later than planned), health and status, delay in days. **Update** gives quick actions (Start, Complete, Skip). Click a row to open the activity.
- **Gantt view**: bars use forecast dates for open activities and actual dates for finished ones, coloured by health, with dependency arrows. Hover for details; click to open.

A blue banner on a Draft plan reminds you to activate it. An orange banner appears when the forecast moves activities past their planned end (section 12).

### 9.2 Details tab

Reference (source document, line, party, party reference, item, quantity), scheduling settings (direction, day mode, holiday list, buffer, order/start/target dates), tracking fields (baseline, revision number, re-plan flag, activated on, completed on, linked ERPNext Project) and notes.

### 9.3 Plan statuses

| Status | Meaning |
|---|---|
| **Draft** | Created, not yet active. Dates can be edited freely. Activities cannot be updated yet. |
| **Planned** | Activated: baseline frozen, owners assigned, nothing started. |
| **In Progress** | At least one activity has started. Set automatically. |
| **Completed** | Every activity is completed or skipped. Set automatically. |
| **On Hold** | Paused by a planner. Activities cannot be updated and reminders stop. |
| **Cancelled** | All open activities are cancelled and their assignments closed. |

### 9.4 Buttons

| Button | Where | What it does |
|---|---|---|
| **Activate** | Draft plans | Freezes the baseline, assigns owners, starts tracking. |
| **Re-plan › Edit Schedule** | Draft, Planned, In Progress | Change durations, predecessors, offsets or owners in a table; dates are recalculated. |
| **Re-plan › Change Target Date** | same | Reschedules to a new target. |
| **Re-plan › Change Template** | same | Switches template; see 12.5. |
| **Re-plan › Apply Forecast** | Planned, In Progress | Moves not-started activities to their forecast dates. |
| **Re-plan › Reschedule From Target** | Planned, In Progress | Schedules again from the start/target date, keeping started and finished activities as they are. |
| **Status › Put On Hold / Resume / Cancel Plan** | | With a reason. |
| **View › Activities / Activity Log / Revisions / (source document)** | | Related records. |

On an active plan, every Re-plan action asks for a **reason** and creates a **revision** (section 12.6).

---

## 10. Working on activities

### 10.1 Finding your work

- **TNA Planner workspace › My Activities**, or the **TNA Plan Activity** list with the **My Activities** button: your open activities.
- **Overdue** button: open activities past their planned end.
- Your ERPNext **ToDo** list: each activity is assigned to its owner.
- **Calendar** and **Gantt** views of TNA Plan Activity (view switcher at the top of the list), coloured by health.
- The daily digest email, if enabled.

### 10.2 Activity statuses

| Status | Meaning |
|---|---|
| **Not Started** | |
| **In Progress** | Work has started; Actual Start is set. |
| **Pending Approval** | Sent for approval (approval activities only). |
| **Rejected** | The approver rejected it; rework and send again. |
| **On Hold** | Paused. |
| **Completed** | Actual End is set. |
| **Skipped** | Not needed for this order (non-mandatory activities only, with a reason). |
| **Cancelled** | The plan was cancelled, or the activity was removed by a template change after it had started. |

### 10.3 Updating an activity

Open the activity (or use **Update** in the plan's table) and click:

- **Start**: asks for the start date (default today).
- **Complete**: asks for the completion date. If it is later than the planned end, it also asks for a **Delay Reason**.
- **More › Skip**: asks why.
- **More › Hold**.
- **More › Reopen**: for planners and managers, on a finished activity.

You can also edit the fields directly and save.

**Rules that may stop an update** (each can be switched in TNA Settings):

- The plan must be active (not Draft, On Hold, Cancelled).
- Dates cannot be in the future. Back-dated entries are allowed up to **Maximum Back-dated Days** (managers are not limited).
- **Starting before predecessors finish**: a warning, or blocked, depending on settings.
- **Delay reason** required when finishing late.
- **Remarks** or an **attachment** required, if set on the activity.
- All **mandatory checklist** items must be ticked.
- Mandatory activities cannot be skipped.
- With *Only Owners Update Their Activities*, an activity owner can update only activities where they are the Owner or Backup.

### 10.4 Bulk update

In the **TNA Plan Activity** list, tick several activities and choose **Actions › Update Status**. Pick the new status, date, delay reason and remarks. Activities that cannot be updated are listed with the reason; the rest are updated.

### 10.5 Approvals

For activities with Completion Mode **Approval** (lab dips, samples, artwork, drawings):

1. The owner works on it, then clicks **Send for Approval** (with notes). Status becomes *Pending Approval*; users with the Approver Role are notified.
2. The approver opens the activity and clicks **Approve** or **Reject** (a reason is required to reject).
3. **Approve** completes the activity with today's date.
4. **Reject** sets it to *Rejected* and notifies the owner. The owner reworks and sends it again, which starts **round 2**, and so on.

Every round is recorded in the **Approval Rounds** table with who sent, who decided, when and the comments. Only users with the approver role (or a TNA Manager) can decide.

### 10.6 Checklists

If the activity has a checklist, tick each check as it is done and save. Who ticked it and when is recorded. The activity cannot be completed until every mandatory check is ticked.

### 10.7 Assignments

Owners receive an ERPNext assignment (ToDo) for each activity:

- **When Predecessors Complete** (default): only once the activities before it are finished, so people see what they can actually work on.
- **At Activation**: all at once.

The assignment closes when the activity is completed, skipped or cancelled, and moves to the new owner if the owner changes.

---

## 11. Automatic progress from ERPNext documents

### 11.1 How it works

When a document type listed under **Progress From Documents** is saved or submitted:

1. TNA Planner looks for the plans the document belongs to:
   - **Automatically**, by following ERPNext's own links back to the Sales Order line: Purchase Order and Material Request lines carry *Sales Order* and *Sales Order Item*, a Purchase Receipt line points at its Purchase Order line, a Work Order has its Sales Order, Delivery Note and Sales Invoice lines point at the Sales Order, a Quality Inspection points at its Purchase Receipt or Delivery Note.
   - **By item**, for documents with no order link (e.g. a BOM), if *Match Open Plans By Item* is ticked: open plans for the same item or item template.
   - **By hand**, using the **TNA Plan** and **TNA Activity** fields in the document's TNA section (or on each line).
2. In each plan it finds the open activities whose **Linked DocType** is this document type and whose **Match Condition** is true for the line.
3. It records the document on the activity (**Linked Documents** table) and updates it:
   - A draft document → the activity is **In Progress**.
   - A submitted document → **Completed** (First Document) or progress % towards the quantity threshold (Quantity).
   - Actual dates come from the document's date (e.g. PO *Transaction Date*, Receipt *Posting Date*), not from the day it was entered.
4. **Cancelling** the document removes it from the activity and moves the activity back (setting *Reverse On Cancel*).

If anything goes wrong in this step, the user's document is still saved; a message says the TNA activities could not be updated and the details are in the Error Log.

### 11.2 Example

Plan for Sales Order line *SO-0001 / Polo Shirt, 3,000 pcs*, template *Apparel - New Style*:

- Purchase raises a **Purchase Order** for fabric from the Sales Order (so each PO line carries the Sales Order reference). On submit, *Fabric Purchase Order* is completed with the PO date. *Trims Purchase Order* is untouched because the fabric item does not match its condition.
- Stores receive part of the fabric on a **Purchase Receipt**. *Fabric In-house* moves to In Progress (or completes, depending on its settings).
- The PO is cancelled by mistake: *Fabric Purchase Order* goes back to Not Started.

### 11.3 When automatic linking does not find the plan

- The document was not created from the Sales Order, so its lines have no Sales Order reference. Fill the **TNA Plan** (and optionally **TNA Activity**) field in the document's TNA section.
- The activity's Match Condition does not match the item. Check the item group, or the condition.
- The plan is Draft, Completed or Cancelled. Only Planned, In Progress and On Hold plans are linked.
- The document type is not enabled under Progress From Documents.

The **Document Linking** setting controls this: *Auto With Manual Override* (default), *Auto* only, or *Manual* only.

---

## 12. Health, forecast and re-planning

### 12.1 Activity health

| Health | When |
|---|---|
| **On Track** | Nothing wrong. |
| **At Risk** | It has not started although its planned start has passed; or its predecessors are still open within the at-risk window of its start; or the forecast says it will finish after its planned end; or it is Rejected or On Hold. |
| **Delayed** | Today is after its planned end and it is not finished. |
| **Completed On Time** / **Completed Late** | Compared with its planned end. |

**Delay (Days)** is how many days the actual (or forecast) end is past the planned end.

### 12.2 Plan health

| Health | When |
|---|---|
| **Delayed** | The projected end is after the target date. |
| **At Risk** | Some activities are delayed or at risk, but the plan can still finish by the target. |
| **On Track** | Otherwise. |
| **Completed On Time / Late** | Compared with the target date. |

Health is recalculated whenever an activity changes, and every night for all open plans.

### 12.3 Forecast

The forecast takes what has actually happened (finished activities keep their actual dates, running ones finish no earlier than today, open ones start no earlier than today) and pushes later activities forward through the dependencies. The plan's **Projected End** is the last forecast date.

### 12.4 When activities slip

The setting **When An Activity Slips** decides what happens to later activities:

- **Suggest** (default): planned dates stay; an orange banner on the plan says how many activities the forecast pushes past their planned end. Click **Re-plan › Apply Forecast** to accept.
- **Auto**: not-started activities move to their forecast dates automatically.
- **None**: nothing moves; only health changes.

The **baseline** never moves, so you can always compare against the original plan.

### 12.5 Changing the template of a live plan

**Re-plan › Change Template**:

- Activities in both templates keep their status, dates and linked documents.
- New activities are added and scheduled.
- Activities not in the new template are deleted if they never started, otherwise marked **Cancelled** (so history is kept).

### 12.6 Revisions

Every re-plan of an active plan (Apply Forecast, Reschedule, Edit Schedule, Change Target Date, Change Template, an automatic re-plan after the Sales Order date changes) creates a **TNA Plan Revision** with:

- the revision number and type,
- the reason,
- previous and new target and planned end,
- a snapshot of every activity's dates before the change.

Open them from **View › Revisions**.

### 12.7 Changes on the Sales Order

If the delivery date or quantity of a submitted Sales Order changes (e.g. with *Update Items*), the plan source settings decide what happens:

- **On Target Date Change**: *Ignore*, *Notify* the plan owner, *Flag For Re-plan* (banner on the plan), or *Auto Re-plan*.
- **On Quantity Change**: *Ignore*, *Update Quantity*, or *Update And Re-plan* (per-quantity durations are recalculated).
- **On Cancel**: *Block* (the Sales Order cannot be cancelled while it has open plans; use **TNA › Cancel Plans** first) or *Cancel Plans* automatically.

### 12.8 Activity Log

Every status change, date change, document link or unlink, approval, escalation, re-plan and template change is written to the **TNA Activity Log** (**View › Activity Log** on the plan). Log entries cannot be edited.

---

## 13. Notifications and escalation

Set up on the **Health & Alerts** tab of TNA Settings.

| Notification | To | When |
|---|---|---|
| Plan activated | Plan owner | At activation |
| Assignment | Activity owner | Standard ERPNext assignment |
| Due soon | Owner | *Remind Before Due* days before the planned end, and on the day |
| Overdue | Owner and backup | Every *Repeat Overdue Reminder Every* days while overdue |
| Escalation | Per level | When overdue for at least the level's days (each level once) |
| Approval needed | Users with the approver role | Sent for approval |
| Approved / Rejected | Owner and backup | Decision made |
| Plan delayed | Plan owner | Plan health turns Delayed |
| Target date changed | Plan owner | With *Notify* or *Flag For Re-plan* |
| Daily digest | Each owner | At *Digest Hour*: overdue, due today, due in the next 7 days |

**Escalation levels** (table): *After Days Overdue* and who to notify: *Plan Owner*, *Owner's Manager* (the *Reports To* of the owner's Employee record), *Escalation User* (from the Responsibility Rule), a *Role*, or a *User*. Two levels are set up at install: 2 days → plan owner, 5 days → owner's manager.

**Channels**: *System Notification* (the bell icon in ERPNext) and/or *Email*. Reminders and the digest need the ERPNext scheduler to be running; emails need an outgoing Email Account.

---

## 14. Reports and the workspace

### 14.1 Workspace

**TNA Planner** in the sidebar / app list shows:

- shortcuts: My Activities, TNA Plan, TNA Matrix, Activity Calendar, Sales Order, TNA Settings;
- number cards: Active TNA Plans, Plans At Risk, Plans Delayed, Overdue Activities, Activities Due This Week;
- charts: Plans by Health, Open Activities by Group, Delayed Activities by Owner;
- links to every list and report.

### 14.2 Reports

| Report | Shows | Typical use |
|---|---|---|
| **TNA Matrix** | One row per plan, one column per activity (in template order). Each cell shows the actual end (✓) or the forecast/planned end, coloured by health. Hover for the planned date. | The classic T&A follow-up sheet for the weekly merchandising meeting. Filter by customer, template, health, owner, target date range. Export to Excel from the menu. |
| **Plans at Risk** | Open plans that are At Risk or Delayed, with projected end, slip days, days left and the first late activities. | Daily review by the merchandising head. |
| **Delay Analysis** | Late activities and delay days grouped by Activity, Activity Group, Owner, Delay Reason, Delay Responsibility, Party or Plan Owner, with a chart. | Root-cause review: how much delay is customer-caused versus internal. |
| **Owner Performance** | Per owner: assigned, completed, on-time %, completed late, average delay, open, overdue. | Team reviews. |
| **Activity Lead Time** | Per activity: average planned vs actual days, variance, fastest, slowest. | Tuning template durations from real history. |

---

## 15. TNA Settings reference

### General tab

| Setting | Default | Meaning |
|---|---|---|
| Enable TNA Planner | On | Off stops all buttons, linking and alerts. |
| Default Company | | Used for manual plans. |
| Default Template Category | | |
| Fallback Activity Owner | | Used by *Assign Fallback Owner*. |
| When No Owner Is Found | Assign Plan Owner | Or *Assign Fallback Owner*, or *Block* plan creation. |
| Planners See Only Their Own Plans | Off | Planners and owners see only plans they own or have activities in. Managers and viewers see all. |
| Plan Sources | Sales Order | See below. |
| Progress From Documents | 12 rows, 8 enabled | See below. |

**Plan Sources** columns: Reference DocType, Enabled, Plan Per (Line / Item Template / Item Group / Document), Create Mode (Manual / Auto On Submit / Prompt On Submit), Default Template; field mapping: Items Table Field, Item Field, Quantity Field, UOM Field, Include Packed Items, Start Date Field, Target Date Field, Party Type, Party Field, Party Reference Field; changes: On Cancel, On Target Date Change, On Quantity Change.

You can add other submittable documents as plan sources (for example Quotation for sampling, Purchase Order for supplier-side TNA, Work Order) by mapping their field names.

**Progress From Documents** columns: DocType, Enabled, Completes On (Submit / Save), Link Per Line, Auto Link, Reverse On Cancel; field mapping: Actual Date Field (blank = posting date, then transaction date, then today), Items Table Field, Quantity Field, Item Field, Match Open Plans By Item.

### Scheduling tab

| Setting | Default | Meaning |
|---|---|---|
| Default Scheduling Direction | Backward | Templates and plans can override. |
| Day Mode | Working Days | |
| Holiday List | | Blank = company default. |
| Duration Includes Start Day | On | |
| Buffer Days Before Target | 0 | Backward plans finish this many working days before the target. |
| When The Plan Ends After The Target | Warn | *Block*, *Warn*, *Compress* (shorten compressible activities proportionally), *Allow As At Risk*. |
| When A Backward Plan Starts In The Past | Warn | *Block*, *Warn*, *Shift To Today* (schedule forward from today instead). |
| When An Activity Slips | Suggest | *Suggest*, *Auto*, *None*. |

### Execution tab

| Setting | Default | Meaning |
|---|---|---|
| Document Linking | Auto With Manual Override | |
| Starting Before Predecessors Finish | Warn | *Warn*, *Block*, *Off*. Never blocks a transaction. |
| Allow Back-dated Actual Dates | On | |
| Maximum Back-dated Days | 7 | Managers are not limited. |
| Delay Reason Mandatory When Late | On | |
| Remarks Mandatory On Completion | Off | |
| Only Owners Update Their Activities | On | |
| Allow Skipping Non-mandatory Activities | On | |
| Quantity Completion Threshold | 100% | Default for *Quantity* completion. |
| Assign Activities To Owners | On | |
| Assign | When Predecessors Complete | Or *At Activation*. |
| Mirror To ERPNext Projects | None | *Task*: a Task per activity; *Project And Tasks*: also a Project per plan. One-way; TNA Planner remains the source of truth. |

### Health & Alerts tab

| Setting | Default | Meaning |
|---|---|---|
| At-risk Window (Days) | 2 | See 12.1. |
| On Track / At Risk / Delayed / Not Due colours | green / amber / red / grey | Used on the plan, matrix and calendar. |
| Enable Notifications | On | |
| System Notification, Email | On, On | |
| Remind Before Due (Days) | 2 | |
| Repeat Overdue Reminder Every (Days) | 1 | |
| Send Daily Digest, Digest Hour | On, 9 | Hour in the site's time zone. |
| Escalation Levels | 2 → Plan Owner; 5 → Owner's Manager | |

---

## 16. Troubleshooting and FAQ

**I don't see the TNA buttons on the Sales Order.**
The Sales Order must be submitted, Sales Order must be enabled under Plan Sources, and you need read access to TNA Plan. After changing TNA Settings, reload the page.

**"No TNA Template given, and no Template Rule or default template matches."**
Pick a template in the dialog, add a Template Rule, or mark a template as Default.

**"No owner found for: …"**
*When No Owner Is Found* is set to Block and the Responsibility Rule that matched does not list those activities. Add them to the rule, or change the setting.

**"The schedule needs to start on …, which is in the past."**
The lead time of the template is longer than the time left before the delivery date. Use a shorter template, a later target date, or change *When A Backward Plan Starts In The Past* to *Shift To Today*.

**"The plan ends on …, after the target date."**
The forward schedule is longer than the time available. See *When The Plan Ends After The Target*.

**"Activate TNA Plan … before updating its activities."**
The plan is still a draft. Click **Activate** on the plan.

**"… completes when it is approved. Use Send for Approval."**
Approval activities are completed by the approver, not by Complete.

**"… finished after its planned end. Select a Delay Reason."**
Pick a delay reason; it feeds the Delay Analysis report.

**"… can be at most 7 days in the past."**
Ask a TNA Manager, or change *Maximum Back-dated Days*.

**A Purchase Order did not complete the activity.**
See 11.3. Check the PO lines have the Sales Order reference (create the PO from the Sales Order or Material Request), the item matches the activity's Match Condition, the plan is active, and Purchase Order is enabled under Progress From Documents.

**All my activities show Delayed / At Risk.**
Check the Holiday List and dates. If an early activity is late, everything after it is forecast late; use **Apply Forecast** to re-plan, or update the late activity.

**Reminders are not arriving.**
The scheduler must be enabled (`bench --site <site> enable-scheduler`) and workers running; email needs a default outgoing Email Account. Check *Enable Notifications* and the channels.

**Can one Sales Order have different templates per line?**
Yes. Choose a template per row in the Create Plans dialog, or let Template Rules decide per item.

**Can I plan colours and sizes of one style together?**
Yes. Set **Plan Per = Item Template** for the plan source: all variants of a template item on the order share one plan, and documents for any of the variants progress it.

**Can I use it without a Sales Order?**
Yes. Create a plan manually (8.2), or add another document type as a plan source.

**Does it change my ERPNext documents?**
It adds a collapsible **TNA** section with two link fields to the document types you enable. It never changes quantities, prices or statuses of your transactions. On uninstall the fields are removed.
