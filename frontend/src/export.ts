import {
	brand,
	confidenceText,
	duration,
	findingSummary,
	evidenceSourceName,
	ids,
	label,
	modes,
	resourceName,
	presentText,
	stamp,
	toolName,
	type Evidence,
	type Report,
	type Trace,
} from "./api";

function plural(count: number, singular: string, pluralForm = `${singular}s`) {
	return `${count} ${count === 1 ? singular : pluralForm}`;
}

function decisionText(value: string) {
	const returned = value.match(
		/^([\w-]+) on ([\w.-]+) returned (\d+) records?\.$/i,
	);
	if (returned) {
		const count = Number(returned[3]);
		return `Retrieved ${plural(count, "record")} using ${toolName(returned[1])} for ${resourceName(returned[2])}.`;
	}
	if (/^Deterministic planner order\.?$/i.test(value))
		return "Actions were selected by the rules-based investigation planner.";
	const stopped = value.match(
		/^Controller stopped with ([\w-]+)\. Diagnosis is ([\w-]+)\.$/i,
	);
	if (stopped) {
		const reason = label(stopped[1]);
		return `The investigation ended because ${reason.toLowerCase()}. Diagnosis status: ${label(stopped[2]).toLowerCase()}.`;
	}
	return value;
}

export function markdown(r: Report, t: Trace, facts: Evidence[] = []) {
	const d = r.diagnosis;
	const evidence = (id: string) => {
		const fact = facts.find((item) => item.evidence_id === id);
		const index = facts.findIndex((item) => item.evidence_id === id);
		const name = fact
			? `Evidence ${String(index + 1).padStart(2, "0")} — ${evidenceSourceName(fact.source_type)} · ${resourceName(fact.resource_id)}`
			: "Evidence record";
		return name;
	};
	const refs = (values: string[]) => values.map(evidence);
	const block = (
		title: string,
		lines: string[],
		empty = "No additional information was recorded.",
	) =>
		`## ${title}\n\n${(lines.length ? lines : [empty]).map((line) => `- ${line}`).join("\n")}`;
	const outcome =
		r.incident_status === "false_alarm"
			? "False alarm"
			: r.incident_status === "confirmed"
				? "Confirmed incident"
				: "Inconclusive investigation";
	const conclusions = [
		`**Outcome:** ${outcome}`,
		`**Severity:** ${label(r.severity)}`,
		`**Failure areas:** ${r.failure_domains.map(label).join(", ") || "None confirmed"}`,
	];
	conclusions.push(`**Summary:** ${findingSummary(r)}`);
	const diagnosis = [
		`**Root cause:** ${presentText(r.incident_status === "false_alarm" ? "Not applicable; no incident was established." : d.root_cause_description || d.unresolved_cause || "The available evidence does not establish the root cause.")}`,
		`**Immediate cause:** ${presentText(d.proximate_cause || "No immediate cause was verified.")}`,
		`**Originating resource:** ${resourceName(d.originating_resource)}`,
		`**Affected resources:** ${d.affected_resources.map(resourceName).join(", ") || "None confirmed"}`,
		`**Root cause confidence:** ${r.incident_status === "false_alarm" ? "Not applicable" : `${label(d.confidence.level)}. ${confidenceText(d.confidence.rationale)}`}`,
	];
	if (d.confidence.uncertainty && r.incident_status !== "false_alarm")
		diagnosis.push(
			`**Confidence note:** ${d.confidence.uncertainty.includes("Ordinal assessment") ? "Confidence reflects the strength of available evidence." : d.confidence.uncertainty}`,
		);
	const claims = d.causal_claims.flatMap((claim) => [
		`${label(claim.role)} — ${label(claim.verification_status)}: ${presentText(claim.description)}`,
		...(claim.supporting_evidence.length
			? [
					`Supporting evidence: ${refs(ids(claim.supporting_evidence)).join("; ")}`,
				]
			: []),
		...(claim.contradictory_evidence.length
			? [
					`Contradictory evidence: ${refs(ids(claim.contradictory_evidence)).join("; ")}`,
				]
			: []),
	]);
	const timeline = r.timeline.map(
		(event) =>
			`${stamp(event.timestamp)} — ${label(event.kind)} for ${resourceName(event.resource_id)}. ${presentText(event.description)} (${label(event.clock)} time; ${label(event.status)}). Evidence: ${refs(ids(event.evidence_references)).join("; ") || "None linked"}`,
	);
	const calls = t.calls.map(
		(call) =>
			`${toolName(call.tool_name)} for ${resourceName(call.resource_id)} — ${label(call.execution_status)} in ${duration(call.execution_duration_ms)}. ${presentText(call.sanitized_error)} Evidence: ${refs(ids(call.retrieved_evidence)).join("; ") || "None retrieved"}`,
	);
	return `${[
		`# ${brand.name} incident report`,
		`Created: ${stamp(d.created)}`,
		block("Signal", [
			`**Source:** ${label(r.original_signal.source)}`,
			`**Resource:** ${resourceName(r.original_signal.resource_id)}`,
			`**Reported at:** ${stamp(r.original_signal.timestamp)}`,
			`**Alert:** ${r.original_signal.message}`,
		]),
		block("Assessment", [
			...conclusions,
			`**Severity basis:** ${presentText(r.assessment?.severity_rationale || "Not recorded")}`,
			`**Investigation completion:** ${label(r.completion_status || "unknown")}`,
		]),
		block("Diagnosis", diagnosis),
		block("Causal claims and evidence", claims),
		block(
			"Evidence gaps",
			r.missing_evidence,
			"No additional evidence gaps were identified.",
		),
		block(
			"Investigation timeline",
			timeline,
			"No timeline events were recorded.",
		),
		block("Investigation activity", [
			...d.decision_summaries.map((decision) =>
				presentText(decisionText(decision)),
			),
			...calls,
			`The investigation stopped because: ${label(r.execution.reason)}.`,
		]),
		block("Execution and usage", [
			`**Mode:** ${modes[r.execution.reasoning_mode]}`,
			`**Duration:** ${duration(r.execution_duration_ms)}`,
			`**Tool calls:** ${r.execution.usage.tool_calls}`,
			`**Model requests:** ${r.execution.usage.model_calls}`,
			`**Tokens:** ${r.execution.usage.token_usage} reported and ${r.execution.usage.estimated_token_usage} estimated`,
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
