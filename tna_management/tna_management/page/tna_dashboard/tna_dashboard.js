// Copyright (c) 2026, Auriga IT and contributors
// For license information, please see license.txt

frappe.pages["tna-dashboard"].on_page_load = (wrapper) => {
	const page = frappe.ui.make_app_page({
		parent: wrapper,
		title: __("TNA Dashboard"),
		single_column: true,
	});
	$(wrapper).addClass("tna-dash-page");
	wrapper.dashboard = new TNADashboard(page);
};

frappe.pages["tna-dashboard"].on_page_show = (wrapper) => {
	wrapper.dashboard && wrapper.dashboard.refresh();
};

const TD_HEALTH = [
	["On Track", "var(--td-green)"],
	["At Risk", "var(--td-amber)"],
	["Delayed", "var(--td-red)"],
	["Completed On Time", "var(--td-blue)"],
	["Completed Late", "var(--td-violet)"],
	["Not Set", "var(--td-grey)"],
];
const TD_BUCKETS = [
	["Completed", "var(--td-blue)"],
	["On Track", "var(--td-green)"],
	["At Risk", "var(--td-amber)"],
	["Delayed", "var(--td-red)"],
];
const TD_COLOR = Object.fromEntries([...TD_HEALTH, ...TD_BUCKETS]);

class TNADashboard {
	constructor(page) {
		this.page = page;
		this.$root = $('<div class="tna-dash"></div>').appendTo(page.body);
		this.make_filters();
		page.set_primary_action(__("Refresh"), () => this.refresh(), "refresh");
		this.$root.on("click", "[data-drill]", (e) => {
			e.preventDefault();
			this.open_drill(this.drills[$(e.currentTarget).attr("data-drill")]);
		});
		this.$root.on("click", "[data-export]", (e) => {
			this.export(this.drills[$(e.currentTarget).attr("data-export")]);
		});
		this.$root.on("click", ".td-drawer-mask, [data-close]", () => this.close_drill());
		$(document).on("keydown.tna_dashboard", (e) => e.key === "Escape" && this.close_drill());
		this.refresh();
	}

	make_filters() {
		const change = () => this.ready && this.refresh();
		const add = (df) => this.page.add_field({ ...df, change });
		this.fields = {
			scope: add({
				fieldname: "scope",
				fieldtype: "Select",
				label: __("Plans"),
				options: ["Active", "Open (with On Hold)", "Completed", "All Activated"],
				default: "Active",
			}),
			company: add({
				fieldname: "company",
				fieldtype: "Link",
				options: "Company",
				label: __("Company"),
			}),
			party: add({
				fieldname: "party",
				fieldtype: "Link",
				options: "Customer",
				label: __("Customer"),
			}),
			tna_template: add({
				fieldname: "tna_template",
				fieldtype: "Link",
				options: "TNA Template",
				label: __("Template"),
			}),
			plan_owner: add({
				fieldname: "plan_owner",
				fieldtype: "Link",
				options: "User",
				label: __("Plan Owner"),
			}),
			from_date: add({
				fieldname: "from_date",
				fieldtype: "Date",
				label: __("Target From"),
			}),
			to_date: add({ fieldname: "to_date", fieldtype: "Date", label: __("Target To") }),
		};
		this.fields.scope.set_input("Active");
		this.ready = true;
	}

	refresh() {
		const filters = {};
		Object.entries(this.fields).forEach(([key, field]) => {
			const value = field.get_value();
			if (value) filters[key] = value;
		});
		const ticket = (this.ticket = (this.ticket || 0) + 1);
		frappe
			.call({
				method: "tna_management.tna_management.page.tna_dashboard.tna_dashboard.get_data",
				args: { filters },
			})
			.then(({ message }) => {
				// a newer filter change wins over a slower earlier response
				if (ticket !== this.ticket || !message) return;
				this.data = message;
				this.render();
			});
	}

	// ------------------------------------------------------------------ helpers
	esc(value) {
		return frappe.utils.escape_html(String(value ?? ""));
	}
	num(value) {
		return format_number(value || 0, null, 0);
	}
	date(value) {
		return value ? frappe.datetime.str_to_user(value) : "";
	}
	user(id) {
		return id ? this.data.user_names[id] || id : __("Unassigned");
	}
	doc_link(doctype, name) {
		return name
			? `<a href="${frappe.utils.get_form_link(doctype, name)}">${this.esc(name)}</a>`
			: "";
	}
	badge(label) {
		return `<span class="td-badge"><span class="td-dot" style="background:${
			TD_COLOR[label] || "var(--td-grey)"
		}"></span>${this.esc(__(label))}</span>`;
	}
	group_by(rows, key) {
		const out = new Map();
		rows.forEach((row) => {
			const k = key(row);
			if (!out.has(k)) out.set(k, []);
			out.get(k).push(row);
		});
		return out;
	}
	sum(rows, field) {
		return rows.reduce((total, row) => total + (row[field] || 0), 0);
	}
	drill(title, kind, rows) {
		const id = `d${Object.keys(this.drills).length}`;
		this.drills[id] = { title, kind, rows };
		return id;
	}
	figure(title, kind, rows, text) {
		return `<button class="td-link" data-drill="${this.drill(title, kind, rows)}">${
			text ?? this.num(rows.length)
		}</button>`;
	}

	// ------------------------------------------------------------------ columns
	columns(kind) {
		const link = (doctype, field) => ({
			html: (r) => this.doc_link(doctype, r[field]),
			value: (r) => r[field] || "",
		});
		const text = (field) => ({
			html: (r) => this.esc(r[field]),
			value: (r) => r[field] || "",
		});
		const date = (field) => ({
			html: (r) => this.date(r[field]),
			value: (r) => r[field] || "",
		});
		const count = (field) => ({
			num: true,
			total: true,
			html: (r) => this.num(r[field]),
			value: (r) => r[field] || 0,
		});
		const badge = (field) => ({
			html: (r) => this.badge(r[field] || "Not Set"),
			value: (r) => r[field] || "Not Set",
		});
		const owner = (field) => ({
			html: (r) => this.esc(this.user(r[field])),
			value: (r) => this.user(r[field]),
		});
		if (kind === "plans") {
			return [
				{ label: __("Plan"), ...link("TNA Plan", "name") },
				{
					label: __("Order"),
					html: (r) => this.doc_link(r.reference_doctype, r.reference_name),
					value: (r) => r.reference_name || "",
				},
				{ label: __("Customer"), ...text("party") },
				{
					label: __("Item"),
					html: (r) => tna_management.thumb(r.item_image) + this.esc(r.item_name || r.item_code),
					value: (r) => r.item_name || r.item_code || "",
				},
				{ label: __("Qty"), ...count("qty") },
				{ label: __("Target Date"), ...date("target_date") },
				{ label: __("Projected End"), ...date("projected_end_date") },
				{
					label: __("Slip (Days)"),
					num: true,
					html: (r) => this.num(r.slip_days),
					value: (r) => r.slip_days,
				},
				{
					label: __("Progress"),
					html: (r) =>
						`<span class="td-progress"><span style="width:${Math.min(
							100,
							r.progress || 0
						)}%"></span></span>${Math.round(r.progress || 0)}%`,
					value: (r) => Math.round(r.progress || 0),
				},
				{ label: __("Health"), ...badge("health") },
				{ label: __("Plan Owner"), ...owner("plan_owner") },
			];
		}
		if (kind === "customers") {
			const figure = (label, field, rows_kind) => ({
				label,
				num: true,
				total: true,
				html: (r) => this.figure(`${r.customer}: ${label}`, rows_kind, r[field]),
				value: (r) => r[field].length,
				all: (rows) =>
					this.figure(
						`${__("All customers")}: ${label}`,
						rows_kind,
						rows.flatMap((r) => r[field])
					),
			});
			return [
				{ label: __("Customer"), ...text("customer") },
				figure(__("Plans"), "plans", "plans"),
				{ label: __("Qty"), ...count("qty") },
				figure(__("On Track"), "on_track", "plans"),
				figure(__("At Risk"), "at_risk", "plans"),
				figure(__("Delayed"), "delayed", "plans"),
				figure(__("Overdue Activities"), "overdue", "activities"),
			];
		}
		return [
			{
				label: __("Activity"),
				html: (r) =>
					`<a href="${frappe.utils.get_form_link(
						"TNA Plan Activity",
						r.name
					)}">${this.esc(r.activity)}</a>`,
				value: (r) => r.activity,
			},
			{ label: __("Plan"), ...link("TNA Plan", "tna_plan") },
			{ label: __("Customer"), ...text("party") },
			{
				label: __("Item"),
				...text("item_name"),
				html: (r) => tna_management.thumb(r.item_image) + this.esc(r.item_name),
			},
			{ label: __("Owner"), ...owner("owner_user") },
			{ label: __("Planned End"), ...date("planned_end") },
			{ label: __("Actual End"), ...date("actual_end") },
			{ label: __("Overdue (Days)"), ...count("overdue_days") },
			{ label: __("Status"), ...text("status") },
			{ label: __("Health"), ...badge("bucket") },
		];
	}

	table(kind, rows) {
		if (!rows.length)
			return `<div class="td-empty">${__("Nothing to show for these filters.")}</div>`;
		const columns = this.columns(kind);
		const head = columns
			.map((c) => `<th class="${c.num ? "td-num" : ""}">${c.label}</th>`)
			.join("");
		const body = rows
			.map(
				(r) =>
					`<tr>${columns
						.map((c) => `<td class="${c.num ? "td-num" : ""}">${c.html(r)}</td>`)
						.join("")}</tr>`
			)
			.join("");
		const foot = columns
			.map((c, i) => {
				if (i === 0) return `<td>${__("Total")} (${this.num(rows.length)})</td>`;
				if (!c.total) return "<td></td>";
				const value = c.all
					? c.all(rows)
					: this.num(rows.reduce((t, r) => t + c.value(r), 0));
				return `<td class="td-num">${value}</td>`;
			})
			.join("");
		return `<div class="td-scroll"><table class="td-table"><thead><tr>${head}</tr></thead><tbody>${body}</tbody><tfoot><tr>${foot}</tr></tfoot></table></div>`;
	}

	panel(title, subtitle, body, { wide, kind, rows } = {}) {
		const exporter =
			rows && rows.length
				? `<button class="btn btn-xs btn-default" data-export="${this.drill(
						title,
						kind,
						rows
				  )}">${__("Export Excel")}</button>`
				: "";
		return `<section class="td-panel ${wide ? "td-wide" : ""}">
			<div class="td-panel-head"><div><h3 class="td-title">${title}</h3><div class="td-sub">${subtitle}</div></div>${exporter}</div>
			${body}
		</section>`;
	}

	// ------------------------------------------------------------------ render
	render() {
		const { plans, activities } = this.data;
		this.drills = {};
		const health = (name) => plans.filter((p) => (p.health || "Not Set") === name);
		const overdue = activities.filter((a) => a.overdue);
		const due = activities.filter((a) => a.due_soon);
		const measured = activities.filter((a) => a.on_time !== null && a.on_time !== undefined);
		const on_time = measured.filter((a) => a.on_time);
		const completed = activities.filter((a) => a.status === "Completed");
		const progress = plans.length ? this.sum(plans, "progress") / plans.length : 0;

		const kpi = (label, value, sub, accent, ink, kind, rows) =>
			`<button class="td-kpi" style="--accent:${accent};--accent-ink:${ink}" data-drill="${this.drill(
				label,
				kind,
				rows
			)}">
				<div class="td-kpi-label">${label}</div><div class="td-kpi-value">${value}</div><div class="td-kpi-sub">${sub}</div>
			</button>`;

		const kpis = [
			kpi(
				__("Plans"),
				this.num(plans.length),
				__("{0} pieces", [this.num(this.sum(plans, "qty"))]),
				"var(--td-blue)",
				"#1d5ba6",
				"plans",
				plans
			),
			kpi(
				__("Plans On Track"),
				this.num(health("On Track").length),
				__("health: on track"),
				"var(--td-green)",
				"#087a08",
				"plans",
				health("On Track")
			),
			kpi(
				__("Plans At Risk"),
				this.num(health("At Risk").length),
				__("late steps, forecast within target"),
				"var(--td-amber)",
				"#8f6200",
				"plans",
				health("At Risk")
			),
			kpi(
				__("Plans Delayed"),
				this.num(health("Delayed").length),
				__("forecast ends after target date"),
				"var(--td-red)",
				"#a92a2a",
				"plans",
				health("Delayed")
			),
			kpi(
				__("Overdue Activities"),
				this.num(overdue.length),
				__("open, planned end before today"),
				"var(--td-orange)",
				"#a8461f",
				"activities",
				overdue
			),
			kpi(
				__("Due In {0} Days", [this.data.due_soon_days]),
				this.num(due.length),
				__("open, planned end from today"),
				"var(--td-violet)",
				"#4a3aa7",
				"activities",
				due
			),
			kpi(
				__("Completed On Time"),
				measured.length ? `${Math.round((on_time.length / measured.length) * 100)}%` : "–",
				__("{0} of {1} completed activities", [
					this.num(on_time.length),
					this.num(measured.length),
				]),
				"var(--td-aqua)",
				"#0f7752",
				"activities",
				measured
			),
			kpi(
				__("Average Progress"),
				`${Math.round(progress)}%`,
				__("{0} of {1} activities completed", [
					this.num(completed.length),
					this.num(activities.length),
				]),
				"var(--td-blue)",
				"#1d5ba6",
				"plans",
				plans
			),
		].join("");

		const customers = [...this.group_by(plans, (p) => p.party || __("Unspecified"))].map(
			([customer, rows]) => {
				const names = new Set(rows.map((p) => p.name));
				return {
					customer,
					plans: rows,
					qty: this.sum(rows, "qty"),
					on_track: rows.filter((p) => p.health === "On Track"),
					at_risk: rows.filter((p) => p.health === "At Risk"),
					delayed: rows.filter((p) => p.health === "Delayed"),
					overdue: overdue.filter((a) => names.has(a.tna_plan)),
				};
			}
		);

		const note = __(
			"As of {0}. Date filters use the plan's Target Date. Overdue and due-soon count Planned and In Progress plans. Click any figure to see the records behind it.",
			[this.date(this.data.as_of)]
		);

		this.$root.html(`
			<div class="td-note">${note}</div>
			<div class="td-kpis">${kpis}</div>
			<div class="td-grid">
				${this.panel(__("Plan Health"), __("Plans by current health"), this.donut(plans), {
					kind: "plans",
					rows: plans,
				})}
				${this.panel(
					__("Deliveries By Month"),
					__("Plans by Target Date month, split by health"),
					this.month_chart(plans),
					{ kind: "plans", rows: plans }
				)}
				${this.panel(
					__("Activities By Group"),
					__("Every activity of these plans, except skipped and cancelled"),
					this.group_chart(activities),
					{ kind: "activities", rows: activities }
				)}
				${this.panel(
					__("Overdue By Owner"),
					__("Open activities past their planned end"),
					this.owner_chart(overdue),
					{ kind: "activities", rows: overdue }
				)}
				${this.panel(
					__("Customer Summary"),
					__("Plans and delays per customer"),
					this.table("customers", customers),
					{ wide: true, kind: "customers", rows: customers }
				)}
				${this.panel(__("Plans"), __("Sorted by Target Date"), this.table("plans", plans), {
					wide: true,
					kind: "plans",
					rows: plans,
				})}
				${this.panel(
					__("Overdue Activities"),
					__("Oldest planned end first"),
					this.table("activities", overdue),
					{ wide: true, kind: "activities", rows: overdue }
				)}
				${this.panel(
					__("Due In {0} Days", [this.data.due_soon_days]),
					__("Planned end from today"),
					this.table("activities", due),
					{ wide: true, kind: "activities", rows: due }
				)}
			</div>
		`);
	}

	donut(plans) {
		if (!plans.length)
			return `<div class="td-empty">${__("No plans for these filters.")}</div>`;
		const parts = TD_HEALTH.map(([name, color]) => ({
			name,
			color,
			rows: plans.filter((p) => (p.health || "Not Set") === name),
		})).filter((p) => p.rows.length);
		let angle = -Math.PI / 2;
		const point = (r, a) => `${80 + r * Math.cos(a)} ${80 + r * Math.sin(a)}`;
		const arcs = parts
			.map((part) => {
				// a single full ring cannot be drawn as one arc
				const sweep = Math.min(
					(part.rows.length / plans.length) * Math.PI * 2,
					Math.PI * 2 - 0.001
				);
				const start = angle;
				const end = (angle += sweep);
				const large = sweep > Math.PI ? 1 : 0;
				const d = `M ${point(72, start)} A 72 72 0 ${large} 1 ${point(72, end)} L ${point(
					48,
					end
				)} A 48 48 0 ${large} 0 ${point(48, start)} Z`;
				return `<path d="${d}" fill="${
					part.color
				}" stroke="#fff" stroke-width="2" data-drill="${this.drill(
					__(part.name),
					"plans",
					part.rows
				)}"><title>${this.esc(__(part.name))}: ${part.rows.length}</title></path>`;
			})
			.join("");
		const legend = parts
			.map(
				(p) =>
					`<div><span>${this.badge(p.name)}</span>${this.figure(
						__(p.name),
						"plans",
						p.rows
					)}</div>`
			)
			.join("");
		return `<div class="td-donut">
			<svg width="160" height="160" viewBox="0 0 160 160" role="img" aria-label="${__(
				"Plan health"
			)}">${arcs}
				<text x="80" y="82" text-anchor="middle" font-size="26" font-weight="700" fill="var(--td-ink)">${
					plans.length
				}</text>
				<text x="80" y="99" text-anchor="middle" font-size="11" fill="var(--td-muted)">${__(
					"plans"
				)}</text>
			</svg>
			<div class="td-donut-legend">${legend}<div class="td-total"><span>${__(
			"Total"
		)}</span>${this.figure(__("All plans"), "plans", plans)}</div></div>
		</div>`;
	}

	bars(groups, series, kind) {
		const max = Math.max(...groups.map(([, rows]) => rows.length));
		return groups
			.map(([label, rows]) => {
				const segments = series
					.map(([name, color, test]) => {
						const part = rows.filter(test);
						if (!part.length) return "";
						const title = `${label}: ${__(name)}`;
						return `<button class="td-seg" style="width:${
							(part.length / max) * 100
						}%;background:${color}" title="${this.esc(title)} (${
							part.length
						})" aria-label="${this.esc(title)} ${
							part.length
						}" data-drill="${this.drill(title, kind, part)}"></button>`;
					})
					.join("");
				return `<div class="td-bar-row"><div class="td-bar-label" title="${this.esc(
					label
				)}">${this.esc(
					label
				)}</div><div class="td-bar">${segments}</div><div class="td-bar-total">${this.figure(
					label,
					kind,
					rows
				)}</div></div>`;
			})
			.join("");
	}

	legend(items) {
		return `<div class="td-legend">${items.map(([name]) => this.badge(name)).join("")}</div>`;
	}

	group_chart(activities) {
		if (!activities.length)
			return `<div class="td-empty">${__("No activities for these filters.")}</div>`;
		const by_group = this.group_by(activities, (a) => a.activity_group || __("Unassigned"));
		const order = [...this.data.groups, __("Unassigned")];
		const groups = [...by_group].sort((a, b) => order.indexOf(a[0]) - order.indexOf(b[0]));
		const series = TD_BUCKETS.map(([name, color]) => [name, color, (a) => a.bucket === name]);
		return (
			this.bars(groups, series, "activities") +
			this.legend(TD_BUCKETS) +
			`<div class="td-sub">${__("Total")}: ${this.figure(
				__("All activities"),
				"activities",
				activities
			)}</div>`
		);
	}

	owner_chart(overdue) {
		if (!overdue.length) return `<div class="td-empty">${__("No overdue activities.")}</div>`;
		const groups = [...this.group_by(overdue, (a) => this.user(a.owner_user))].sort(
			(a, b) => b[1].length - a[1].length
		);
		return (
			`<div style="max-height:260px;overflow:auto">${this.bars(
				groups,
				[["Overdue", "var(--td-red)", () => true]],
				"activities"
			)}</div>` +
			`<div class="td-sub">${__("Total")}: ${this.figure(
				__("Overdue activities"),
				"activities",
				overdue
			)}</div>`
		);
	}

	month_chart(plans) {
		if (!plans.length)
			return `<div class="td-empty">${__("No plans for these filters.")}</div>`;
		const months = [...this.group_by(plans, (p) => (p.target_date || "").slice(0, 7))].sort();
		const max = Math.max(...months.map(([, rows]) => rows.length));
		const used = TD_HEALTH.filter(([name]) =>
			plans.some((p) => (p.health || "Not Set") === name)
		);
		const columns = months
			.map(([month, rows]) => {
				const label = month ? moment(`${month}-01`).format("MMM YY") : __("No Date");
				const segments = used
					.map(([name, color]) => {
						const part = rows.filter((p) => (p.health || "Not Set") === name);
						if (!part.length) return "";
						return `<button class="td-seg" style="height:${
							(part.length / max) * 120
						}px;background:${color}" title="${label}: ${this.esc(__(name))} (${
							part.length
						})" aria-label="${label} ${this.esc(__(name))} ${
							part.length
						}" data-drill="${this.drill(
							`${label}: ${__(name)}`,
							"plans",
							part
						)}"></button>`;
					})
					.join("");
				return `<div class="td-col"><div class="td-col-value">${this.figure(
					label,
					"plans",
					rows
				)}</div><div class="td-col-stack">${segments}</div><div class="td-col-label">${label}</div></div>`;
			})
			.join("");
		return `<div class="td-columns">${columns}</div>${this.legend(
			used
		)}<div class="td-sub">${__("Total")}: ${this.figure(
			__("All plans"),
			"plans",
			plans
		)}</div>`;
	}

	// ------------------------------------------------------------------ drill and export
	open_drill(drill) {
		if (!drill) return;
		this.close_drill();
		const id = this.drill(drill.title, drill.kind, drill.rows);
		this.$root.append(`
			<div class="td-drawer-mask"></div>
			<aside class="td-drawer" role="dialog" aria-label="${this.esc(drill.title)}">
				<div class="td-panel-head">
					<h3 class="td-title">${this.esc(drill.title)}</h3>
					<div class="td-drawer-actions">
						${
							drill.rows.length
								? `<button class="btn btn-xs btn-default" data-export="${id}">${__(
										"Export Excel"
								  )}</button>`
								: ""
						}
						<button class="btn btn-xs btn-default" data-close>${__("Close")}</button>
					</div>
				</div>
				<div class="td-sub">${__("{0} records", [this.num(drill.rows.length)])}</div>
				${this.table(drill.kind, drill.rows)}
			</aside>`);
	}

	close_drill() {
		this.$root.find(".td-drawer, .td-drawer-mask").remove();
	}

	export(drill) {
		if (!drill) return;
		const columns = this.columns(drill.kind);
		open_url_post(
			"/api/method/tna_management.tna_management.page.tna_dashboard.tna_dashboard.export",
			{
				title: drill.title,
				columns: JSON.stringify(columns.map((c) => c.label)),
				rows: JSON.stringify(drill.rows.map((r) => columns.map((c) => c.value(r)))),
			}
		);
	}
}
