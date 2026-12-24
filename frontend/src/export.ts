import { brand, ids, stamp, type Report, type Trace } from "./api";
export function markdown(r: Report, t: Trace) {
	const d = r.diagnosis,
		c = r.execution;
	const block = (title: string, lines: string[]) =>
		"## " +
		title +
		"\n\n" +
		(lines.length ? lines : ["None recorded."])
			.join("\n")
			.split(/\r?\n/)
			.map((line) => `    ${line}`.trimEnd())
			.join("\n");
	return `${[
		`# ${brand.name} investigation ${r.investigation_id}`,
		block("Signal", [JSON.stringify(r.original_signal, null, 2)]),
		block("Outcome", [
			[r.incident_status, r.severity, ...r.failure_domains].join(" / "),
			r.investigation_summary,
		]),
		block("Diagnosis", [
			d.root_cause_description ||
				d.unresolved_cause ||
				"No root cause established.",
			d.proximate_cause || "No proximate failure established.",
			`Origin: ${d.originating_resource || "Unverified"}`,
			`Affected: ${d.affected_resources.join(", ")}`,
			`${d.confidence.level} · ${d.confidence.rationale}`,
			d.confidence.uncertainty || "",
		]),
		block(
			"Claims and citations",
			d.causal_claims.flatMap((a) => [
				`${a.role} / ${a.verification_status} / ${a.description}`,
				[a.relationship, ids(a.supporting_evidence).join(", ")]
					.filter(Boolean)
					.join(" \u00b7 "),
				`Counterevidence: ${ids(a.contradictory_evidence).join(", ")}`,
			]),
		),
		block("Missing evidence", r.missing_evidence),
		block(
			"Timeline",
			r.timeline.map((e) =>
				[
					stamp(e.timestamp),
					e.clock,
					e.source,
					e.description,
					ids(e.evidence_references).join(", "),
				].join(" · "),
			),
		),
		block("Recorded decisions and calls", [
			...d.decision_summaries,
			...t.calls.map((a) =>
				[
					a.tool_name,
					a.execution_status,
					`${a.execution_duration_ms} ms`,
					ids(a.retrieved_evidence),
				].join(" · "),
			),
		]),
		block("Usage", [
			c.reasoning_mode,
			`${r.execution_duration_ms} ms`,
			JSON.stringify(c.usage),
			c.reason,
		]),
	].join("\n\n")}\n`;
}
export function download(name: string, text: string) {
	const url = URL.createObjectURL(
		new Blob([text], {
			type: name.endsWith(".md") ? "text/markdown" : "application/json",
		}),
	);
	const a = document.createElement("a");
	a.href = url;
	a.download = name;
	a.click();
	setTimeout(() => URL.revokeObjectURL(url), 1000);
}
