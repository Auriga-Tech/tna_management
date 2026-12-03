// Copyright (c) 2026, Auriga IT and contributors
// For license information, please see license.txt

const ACT = "tna_management.tna_management.doctype.tna_plan_activity.tna_plan_activity";

frappe.ui.form.on("TNA Plan Activity", {
	setup(frm) {
		frm.set_query("delay_reason", () => ({ filters: { disabled: 0 } }));
	},

	refresh(frm) {
		if (frm.is_new()) return;
		if (frm.doc.health)
			frm.page.set_indicator(__(frm.doc.health), tna_management.indicator(frm.doc.health));
		frm.toggle_display(
			["delay_reason", "delay_remarks"],
			!!(frm.doc.delay_days || frm.doc.delay_reason || frm.doc.health === "Delayed")
		);
		show_intro(frm);
		add_buttons(frm);
	},
});

function show_intro(frm) {
	frm.set_intro("");
	const d = frm.doc;
	if (d.plan_status === "Draft") {
		frm.set_intro(
			__("The plan is still a draft. Activate it before updating activities."),
			"blue"
		);
	} else if (
		d.completion_mode === "Linked Document" &&
		!tna_management.DONE.includes(d.status)
	) {
		frm.set_intro(
			__("Moves forward on its own when a {0} for this order is saved or submitted.", [
				__(d.linked_doctype),
			]),
			"blue"
		);
	} else if (d.status === "Pending Approval") {
		frm.set_intro(__("Waiting for approval (round {0}).", [d.approval_round]), "orange");
	} else if (d.status === "Rejected") {
		frm.set_intro(
			__("Rejected in round {0}. Rework and send it for approval again.", [
				d.approval_round,
			]),
			"red"
		);
	}
}

function add_buttons(frm) {
	const d = frm.doc;
	if (!["Planned", "In Progress"].includes(d.plan_status)) return;
	if (!frm.perm[0] || !frm.perm[0].write) return;
	const update = (status) => tna_management.update_status(d, status, () => frm.reload_doc());

	tna_management.next_actions(d.status, d.completion_mode).forEach((s) => {
		if (s === "Send for Approval") {
			frm.add_custom_button(__("Send for Approval"), () =>
				frappe.prompt(
					{
						fieldname: "remarks",
						fieldtype: "Small Text",
						label: __("Notes for the approver"),
					},
					({ remarks }) =>
						frappe
							.call(`${ACT}.send_for_approval`, { name: d.name, remarks })
							.then(() => frm.reload_doc()),
					__("Send for Approval"),
					__("Send")
				)
			).addClass("btn-primary");
			return;
		}
		const label = {
			"In Progress": __("Start"),
			Completed: __("Complete"),
			Skipped: __("Skip"),
			"On Hold": __("Hold"),
		}[s];
		const btn = frm.add_custom_button(
			label || __(s),
			() => update(s),
			["Skipped", "On Hold"].includes(s) ? __("More") : null
		);
		if (s === "Completed") btn.addClass("btn-primary");
	});

	if (d.status === "Pending Approval") {
		const decide = (approved) =>
			frappe.prompt(
				[
					{
						fieldname: "comments",
						fieldtype: "Small Text",
						label: approved ? __("Comments") : __("Reason for rejection"),
						reqd: approved ? 0 : 1,
					},
				],
				({ comments }) =>
					frappe
						.call(`${ACT}.decide_approval`, {
							name: d.name,
							approved: approved ? 1 : 0,
							comments,
						})
						.then(() => frm.reload_doc()),
				approved ? __("Approve") : __("Reject"),
				approved ? __("Approve") : __("Reject")
			);
		frm.add_custom_button(__("Approve"), () => decide(true)).addClass("btn-primary");
		frm.add_custom_button(__("Reject"), () => decide(false));
	}
	if (d.completion_mode === "Custom Handler" && !tna_management.DONE.includes(d.status)) {
		frm.add_custom_button(__("Check Now"), () =>
			frappe
				.call(`${ACT}.check_custom_handler`, { name: d.name })
				.then(() => frm.reload_doc())
		);
	}
	if (
		tna_management.DONE.includes(d.status) &&
		frappe.user.has_role(["TNA Manager", "TNA Planner", "System Manager"])
	) {
		frm.add_custom_button(__("Reopen"), () => update("In Progress"), __("More"));
	}
	frm.add_custom_button(
		__("Plan"),
		() => frappe.set_route("Form", "TNA Plan", d.tna_plan),
		__("View")
	);
}
