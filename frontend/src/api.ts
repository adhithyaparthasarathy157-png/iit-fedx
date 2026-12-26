import { useEffect, useState } from "react";
export const brand = {
	name: "NEXUS",
	subtitle: "Incident Intelligence Platform",
};
export const modes = {
	offline_deterministic: "Rules-Based Analysis",
	simulated_ai: "AI Simulation",
	ai_assisted: "AI-Assisted Investigation",
};
export type Mode = keyof typeof modes;
export interface Runtime {
	resources: string[];
	demos: string[];
	ai_configured: boolean;
	catalog_available: boolean;
	provider: string;
	model_identifier: string | null;
	model_available: boolean;
	connection_status: string;
	reasoning_mode: Mode;
	model_calls: number;
	reported_tokens: number;
	estimated_tokens: number;
}
export interface Summary {
	investigation_id: string;
	resource: string;
	domains: string[];
	outcome: string;
	severity: string;
	duration: number;
	created: string;
	mode: Mode;
}
export type Ref = { evidence_id: string };
export interface Evidence extends Ref {
	source_type: string;
	resource_id: string;
	event_timestamp: string | null;
	retrieved_at: string;
	retrieval_tool: string;
	tool_version: string;
	tool_call_id: string;
	content_integrity_hash: string;
	redaction_applied: boolean;
	sanitized_content: string;
	content_truncated: boolean;
	source_category?: string | null;
	ingestion?: string | null;
	source_file?: string | null;
	record_reference?: string | number | null;
}
type Confidence = {
	level: string;
	rationale: string;
	uncertainty: string | null;
};
type Claim = {
	claim_id: string;
	role: string;
	description: string;
	relationship: string;
	source_resource: string;
	target_resource: string;
	verification_status: string;
	supporting_evidence: Ref[];
	contradictory_evidence: Ref[];
	uncertainty: string | null;
};
type Revision = {
	hypothesis_id: string;
	status: string;
	supporting_evidence_ids: string[];
	contradictory_evidence_ids: string[];
	contextual_evidence_ids: string[];
};
type Hypothesis = Revision & {
	description: string;
	proposed_failure_domain: string;
	confidence: Confidence;
	required_additional_evidence: string[];
	contextual_ids: string[];
};
type Event = {
	event_id: string;
	timestamp: string;
	source: string;
	resource_id: string;
	kind: string;
	description: string;
	status: string;
	clock: string;
	timestamp_uncertainty_note: string | null;
	collected: string | null;
	evidence_references: Ref[];
};
type Call = {
	tool_call_id: string;
	started_at: string;
	tool_name: string;
	operation: string;
	resource_id: string;
	execution_status: string;
	execution_duration_ms: number;
	retrieved_evidence: Ref[];
	sanitized_error: string | null;
};
export type Trace = {
	calls: Call[];
	decision_summaries: string[];
	reasoning_mode: Mode;
	execution: Report["execution"];
	level2_events?: Level2Event[];
};
export type Level2Event = {
	event_id: string;
	investigation_id: string;
	package_id: string;
	package_version: number;
	stage:
		| "eligibility_assessed"
		| "remediation_proposed"
		| "risk_assessed"
		| "impact_assessed"
		| "validation_planned"
		| "rollback_planned"
		| "safety_checked"
		| "package_generated"
		| "awaiting_human_review"
		| "human_approved"
		| "human_rejected"
		| "revision_requested";
	actor: "nexus" | "human";
	summary: string;
	occurred_at: string;
};
export type HypothesisLifecycleEvent = {
	event_id: string;
	plan_id: string;
	sequence: number;
	kind: "evaluated" | "no_candidate";
	hypothesis_id: string | null;
	failure_domain: string | null;
	status: string | null;
	confidence_level: "insufficient" | "unknown" | "low" | "medium" | "high" | null;
	supporting_evidence_ids: string[];
	contradictory_evidence_ids: string[];
	contextual_evidence_ids: string[];
	test_sources: string[];
	summary: string;
};
export type ApprovalSummary = {
	package_id: string;
	investigation_id: string;
	version: number;
	created_at: string;
	review_status: string;
};
export type Signal = {
	source: string;
	resource_id: string;
	timestamp: string;
	message: string;
	severity_hint?: string;
	correlation_id?: string;
};
export type UploadCategory =
	| "application_logs"
	| "infrastructure_logs"
	| "metrics"
	| "pipeline_history"
	| "schema_snapshots"
	| "database_errors"
	| "configuration_history"
	| "deployment_history"
	| "permission_observations"
	| "dependency_relationships"
	| "api_responses"
	| "data_quality"
	| "cloud_services"
	| "historical_incidents";
export type EvidenceUpload = {
	filename: string;
	category?: UploadCategory | null;
	content: string;
	field_mapping: Record<string, string>;
};
export type UploadPreview = {
	files: {
		filename: string;
		category: UploadCategory | null;
		accepted_records: number;
		rejected_records: number;
		messages: string[];
	}[];
	accepted_records: number;
	rejected_records: number;
	usable: boolean;
};
export type LiveStatus = {
	configured: boolean;
	status: string;
	resource: string | null;
	recent_observations: number;
	rejected_records: number;
};
export type LiveObservation = {
	source: string;
	resource: string;
	timestamp: string;
	message: string;
	severity: string | null;
	correlation_id: string | null;
};
export type LiveSnapshot = {
	status: string;
	resource: string | null;
	rejected_records: number;
	observations: LiveObservation[];
};
export interface Report {
	investigation_id: string;
	incident_status: string;
	severity: string;
	failure_domains: string[];
	original_signal: Signal;
	execution_duration_ms: number;
	investigation_summary: string;
	missing_evidence: string[];
	limitations: string[];
	termination_reason: string;
	completion_status?: "complete" | "partial" | "interrupted" | "unknown";
	assessment?: { severity_rationale: string };
	diagnosis: {
		created: string;
		root_cause_description: string | null;
		proximate_cause: string | null;
		originating_resource: string | null;
		unresolved_cause: string | null;
		confidence: Confidence;
		root_cause_confidence?: Confidence | null;
		resolution: string;
		causal_claims: Claim[];
		causal_chain: string[];
		affected_resources: string[];
		contributing_conditions: string[];
		supporting_evidence: Ref[];
		contradictory: Ref[];
		alternative_hypotheses: Hypothesis[];
		decision_summaries: string[];
	};
	timeline: Event[];
	dependency_nodes: {
		node_id: string;
		resource_name: string;
		resource_type: string;
	}[];
	dependency_edges: {
		source_node_id: string;
		target_node_id: string;
		relationship_type: string;
		evidence_references: Ref[];
	}[];
	impacts: { resource: string; status: string; evidence: Ref[] }[];
	execution: {
		reasoning_mode: Mode;
		usage: {
			tool_calls: number;
			model_calls: number;
			token_usage: number;
			estimated_token_usage: number;
		};
		reason: string;
		outcome: string;
		steps: {
			call_id: string;
			selection_summary: string;
			selection_method: string;
			sequence: number;
		}[];
		reasoning_events: {
			sequence: number;
			request_id: string;
			mode: string;
			provider: string;
			model_id: string;
			attempts: number;
			usage_measurement: string;
			status: string;
			summary: string;
			revisions: Revision[];
			evidence_ids: string[];
			fallback: boolean;
		}[];
		hypothesis_events?: HypothesisLifecycleEvent[];
	};
}
export function label(s?: string | null) {
	if (!s) return "Unknown";
	const meanings: Record<string, string> = {
		low_value: "Further investigation was unlikely to add useful evidence",
		false_alarm: "False alarm",
		confirmed: "Confirmed incident",
		inconclusive: "Inconclusive investigation",
		response_received: "Verified by a recorded provider response",
		root_cause: "Root cause",
		data_pipeline: "Data pipeline",
		data_quality: "Data quality",
		api_dependency: "API dependency",
		schema_contract: "Schema compatibility",
		sql_transformation: "SQL transformation",
		rate_limit: "Rate limit",
		cloud_service: "Cloud service",
		ai_assisted: "AI-assisted",
		openai: "OpenAI",
		anthropic: "Anthropic",
		google: "Google",
		gpt: "GPT",
		log: "Log analysis",
		metric: "Metric review",
		trace: "Trace review",
		schema: "Schema inspection",
		pipeline: "Pipeline run",
		dependency: "Dependency analysis",
		database: "Database record",
		ticket: "Ticket",
		configuration: "Configuration",
		cloud_audit: "Cloud audit",
		source_code: "Source code review",
		application_code: "Application code",
		service_access: "Service access",
		no_supported_candidate: "No diagnosis was supported",
		budget_exhausted: "Investigation budget reached",
		deadline_exceeded: "Investigation time limit reached",
		provider_error: "AI provider unavailable",
		invalid_response: "Response could not be validated",
		origin_unresolved: "Root cause undetermined",
		connected: "Connected",
		unconfigured: "Not configured",
		remote_unchecked: "Not checked for remote provider",
		model_unavailable: "Configured model not found",
		unavailable: "Unavailable",
		direct: "Direct impact",
		potential: "Potential impact",
		observed_propagation: "Observed propagation",
		no_eligible_actions: "No suitable investigation actions were available",
		sources_unavailable: "Evidence sources were unavailable",
		execution_failure: "An investigation action failed",
		authorization_rejected: "An action was blocked by access policy",
		timeout: "The investigation timed out",
		model_budget_exhausted: "Model request budget reached",
		context_limit_exceeded: "Available context limit reached",
		invalid_model_response: "Model response could not be validated",
		outcome_unknown: "Outcome could not be confirmed",
		in_progress: "In progress",
		completed: "Completed",
		succeeded: "Completed",
		failed: "Failed",
		rejected: "Blocked",
		partial: "Partial",
		timed_out: "Timed out",
		untested: "Not yet assessed",
		investigating: "Under investigation",
		supported: "Supported",
		observed: "Observed",
		excluded: "Excluded",
		context: "Context only",
		disputed: "Conflicting evidence",
	};
	if (meanings[s]) return meanings[s];
	return s
		.replace(/([a-z0-9])([A-Z])/g, "$1 $2")
		.replace(/[_-]+/g, " ")
		.replace(/\b(api|etl|gcp|iam|id|sql|utc)\b/gi, (word) => word.toUpperCase())
		.replace(/\b\w/g, (word) => word.toUpperCase());
}
const resourceNames: Record<string, string> = {
	shipment_transformation: "Shipment Transformation",
	"shipment-transformation": "Shipment Transformation",
	billing_etl: "Billing ETL",
	"billing-etl": "Billing ETL",
	raw_shipments: "Raw Shipments",
	"raw-shipments": "Raw Shipments",
	delivery_dashboard: "Delivery Dashboard",
	"delivery-dashboard": "Delivery Dashboard",
	tracking_api: "Tracking API",
	"tracking-api": "Tracking API",
	transform: "Shipment Transformation",
	orders: "Orders",
};
export const resourceName = (s?: string | null) =>
	s ? resourceNames[s] || label(s) : "Resource not identified";
const evidenceSources: Record<string, string> = {
	log: "Log Analysis",
	metric: "Metric Review",
	trace: "Trace Review",
	schema: "Schema Inspection",
	pipeline: "Pipeline Run",
	dependency: "Dependency Analysis",
	database: "Database Record",
	ticket: "Ticket",
	configuration: "Configuration Record",
	data_quality: "Data Quality Check",
	cloud_audit: "Cloud Audit",
	source_code: "Source Code Review",
};
export const evidenceSourceName = (s?: string | null) =>
	s ? evidenceSources[s] || label(s) : "Evidence source";
export function investigationTitle(
	summary: Pick<Summary, "outcome" | "domains">,
) {
	if (summary.outcome === "false_alarm") return "False Alarm";
	if (summary.outcome === "inconclusive") return "Investigation Inconclusive";
	const titles: Record<string, string> = {
		schema_contract: "Schema Compatibility Failure",
		sql_transformation: "SQL Transformation Failure",
		authorization: "Service Access Denied",
		authentication: "Authentication Failure",
		api_dependency: "API Dependency Failure",
		rate_limit: "API Rate Limit Reached",
		data_quality: "Data Quality Check Failed",
		application_code: "Application Runtime Failure",
		data_pipeline: "Data Pipeline Failure",
		connectivity: "Service Connectivity Failure",
		configuration: "Configuration Failure",
	};
	const domain = summary.domains[0];
	return domain
		? titles[domain] || `${label(domain)} Incident`
		: label(summary.outcome);
}
const tools: Record<string, string> = {
	audit_schema: "Schema Inspection",
	audit_logs: "Log Analysis",
	audit_dependencies: "Dependency Analysis",
	audit_metrics: "Metric Review",
	audit_configuration: "Configuration Review",
	audit_data_quality: "Data Quality Review",
	audit_pipelines: "Pipeline Review",
	audit_cloud: "Cloud Audit",
	audit_source_code: "Source Code Review",
	feed_logs: "Log Analysis",
	inspect_schema: "Schema Inspection",
	inspect_metrics: "Metric Review",
	inspect_dependencies: "Dependency Analysis",
};
export const toolName = (s?: string | null) =>
	s ? tools[s] || label(s) : "Investigation action";
export function presentText(value?: string | null) {
	if (!value) return "";
	return value
		.replace(
			/\b[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}\b/gi,
			"record reference",
		)
		.replace(/\b[0-9a-f]{64}\b/gi, "integrity digest")
		.replace(
			/\b\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})\b/g,
			(token) => stamp(token),
		)
		.replace(/\b[a-z][a-z0-9]*(?:[_-][a-z0-9]+)+\b/gi, (token) => {
			const normalized = token.toLowerCase();
			return (
				resourceNames[normalized] || tools[normalized] || label(normalized)
			);
		});
}
export function observationPreview(value: string, maximum = 150) {
	let readable = value;
	try {
		const parsed: unknown = JSON.parse(value);
		if (parsed && typeof parsed === "object" && !Array.isArray(parsed)) {
			readable =
				Object.entries(parsed)
					.filter(
						([, item]) =>
							item === null ||
							["string", "number", "boolean"].includes(typeof item),
					)
					.map(([key, item]) => `${label(key)}: ${String(item)}`)
					.join("; ") || "Structured observation recorded.";
		} else if (Array.isArray(parsed)) {
			readable = parsed.length
				? `${parsed.length === 1 ? "One record was" : `${parsed.length} records were`} returned.`
				: "No records were returned.";
		} else if (typeof parsed === "string") readable = parsed;
	} catch {
		// Plain-text observations are already the most readable representation.
	}
	const text = presentText(readable).replace(/\s+/g, " ").trim();
	return text.length > maximum ? `${text.slice(0, maximum - 1)}…` : text;
}
export function observationFields(value: string) {
	const sensitiveField = (name: string) =>
		/(?:^|_)(?:id|uuid|hash|token|secret|password|email|phone)(?:_|$)/i.test(
			name.replace(/([a-z0-9])([A-Z])/g, "$1_$2"),
		);
	const readableValue = (item: unknown) => {
		if (item === null) return "No value recorded";
		if (Array.isArray(item)) return `${item.length} values recorded`;
		if (typeof item === "object") return "Structured value recorded";
		return presentText(String(item));
	};
	try {
		const parsed: unknown = JSON.parse(value);
		if (Array.isArray(parsed))
			return parsed.length
				? parsed.slice(0, 20).flatMap((record, index) => {
						if (record && typeof record === "object" && !Array.isArray(record))
							return Object.entries(record)
								.filter(([name]) => !sensitiveField(name))
								.map(([name, item]) => ({
									name: `Record ${index + 1} · ${label(name)}`,
									value: readableValue(item),
								}));
						return [
							{ name: `Record ${index + 1}`, value: readableValue(record) },
						];
					})
				: [{ name: "Observation", value: "No records were returned." }];
		if (parsed && typeof parsed === "object")
			return Object.entries(parsed)
				.filter(([name]) => !sensitiveField(name))
				.map(([name, item]) => ({
					name: label(name),
					value: readableValue(item),
				}));
		return [{ name: "Observation", value: readableValue(parsed) }];
	} catch {
		return [{ name: "Observation", value: presentText(value) }];
	}
}
export function decisionSummary(value: string) {
	if (value === "Deterministic planner order.")
		return "Selected by investigation rules.";
	const action = value.match(
		/^([\w-]+) on ([\w.-]+) returned (\d+) records?\.$/i,
	);
	if (action) {
		const count = Number(action[3]);
		return `Retrieved ${count} ${count === 1 ? "record" : "records"} using ${toolName(action[1])} for ${resourceName(action[2])}.`;
	}
	return presentText(value);
}
export function hypothesisStatus(value: string) {
	if (value === "inconclusive") return "Insufficient evidence";
	if (value === "rejected") return "Rejected by evidence";
	return label(value);
}
export const duration = (milliseconds: number) =>
	milliseconds < 1000
		? `${milliseconds} ms`
		: `${(milliseconds / 1000).toFixed(milliseconds >= 10_000 ? 0 : 1)} s`;
const countText = (count: number, singular: string, plural = `${singular}s`) =>
	`${count} ${count === 1 ? singular : plural}`;
export function confidenceText(rationale: string) {
	const match = rationale.match(
		/^(\d+) supporting observations across (\d+) source types, (\d+) counterobservations, (\d+) supported candidates and (\d+) gaps\.\s*(.*)$/,
	);
	if (!match) return rationale;
	const [, observations, sources, contradictions, , gaps, conclusion] = match;
	return [
		`${countText(Number(observations), "observation")} from ${countText(Number(sources), "source category", "source categories")} ${Number(observations) === 1 ? "supports" : "support"} this assessment.`,
		Number(contradictions)
			? `${countText(Number(contradictions), "contradictory observation")} ${Number(contradictions) === 1 ? "was" : "were"} found.`
			: "No contradictory evidence was found.",
		Number(gaps)
			? `${countText(Number(gaps), "evidence gap")} ${Number(gaps) === 1 ? "remains" : "remain"}.`
			: "No evidence gaps remain.",
		conclusion,
	]
		.filter(Boolean)
		.join(" ");
}
export function findingSummary(report: Report) {
	const resource = resourceName(report.original_signal.resource_id);
	if (report.incident_status === "false_alarm")
		return `The available evidence did not confirm an incident involving ${resource}.`;
	if (report.diagnosis.root_cause_description)
		return `The evidence verified the root cause: ${report.diagnosis.root_cause_description}`;
	if (report.diagnosis.proximate_cause)
		return `The investigation confirmed an operational failure involving ${resource}. Immediate cause: ${report.diagnosis.proximate_cause} The available evidence does not establish the underlying root cause.`;
	return "The signal could not be classified from the available evidence.";
}
export const stamp = (s?: string | null) => {
	if (!s) return "Time unavailable";
	const date = new Date(s);
	return Number.isNaN(date.valueOf())
		? "Time unavailable"
		: `${new Intl.DateTimeFormat("en-GB", {
				day: "2-digit",
				month: "short",
				year: "numeric",
				hour: "2-digit",
				minute: "2-digit",
				hour12: true,
				timeZone: "UTC",
			})
				.format(date)
				.replace(/\b(am|pm)\b/i, (period) => period.toUpperCase())} UTC`;
};
export const utcMinute = (s?: string | null) => {
	if (!s) return "";
	const date = new Date(s);
	return Number.isNaN(date.valueOf()) ? "" : date.toISOString().slice(0, 16);
};
export const short = (s: string) => s.slice(0, 8);
export const unique = (a: string[]) => [...new Set(a)];
export const path = (id: string, tab = "overview") => `/report/${id}/${tab}`;
export const ids = (refs: Ref[]) => refs.map((r) => r.evidence_id);
async function request<T>(url: string, init?: RequestInit): Promise<T> {
	let response: Response;
	try {
		response = await fetch(url, {
			cache: "no-store",
			signal: AbortSignal.timeout(init?.method ? 930000 : 15000),
			...init,
		});
	} catch {
		throw new Error(
			init?.method
				? "Connection interrupted. Check history before starting another run."
				: "Backend unavailable. Check the local server and retry.",
		);
	}
	if (!response.ok)
		throw new Error(
			response.status === 404
				? "Investigation or evidence not found."
				: response.status === 422
					? "Check the signal fields and authorized resource."
					: response.status === 409
						? "AI provider configuration required."
						: "Request failed. Check the server and source availability.",
		);
	return response.json();
}
async function evidence(base: string) {
	const facts: Evidence[] = [];
	for (let offset = 0; offset <= 4096; offset += 256) {
		const page = await request<Evidence[]>(
			`${base}/evidence?limit=256&offset=${offset}`,
		);
		facts.push(...page);
		if (page.length < 256) return facts;
	}
	throw new Error(
		"Evidence exceeds the local viewer limit. Inspect the report through the API.",
	);
}
export const api = {
	runtime: () => request<Runtime>("/runtime"),
	health: () => request<{ version: string }>("/health"),
	history: () => request<Summary[]>("/investigations"),
	start: (mode: Mode, scenario?: string, signal?: Signal) =>
		request<Report>(
			(scenario
				? `/demos/${encodeURIComponent(scenario)}`
				: "/investigations") +
				"?mode=" +
				mode,
			{
				method: "POST",
				headers: { "Content-Type": "application/json" },
				body: signal ? JSON.stringify(signal) : undefined,
			},
		),
	previewUpload: (signal: Signal, files: EvidenceUpload[]) =>
		request<UploadPreview>("/investigations/upload/preview", {
			method: "POST",
			headers: { "Content-Type": "application/json" },
			body: JSON.stringify({ signal, files }),
		}),
	startUpload: (mode: Mode, signal: Signal, files: EvidenceUpload[]) =>
		request<{ report: Report; ingestion: UploadPreview }>(
			`/investigations/upload?mode=${mode}`,
			{
				method: "POST",
				headers: { "Content-Type": "application/json" },
				body: JSON.stringify({ signal, files }),
			},
		),
	liveStatus: () => request<LiveStatus>("/live/status"),
	liveObservations: () => request<LiveSnapshot>("/live/observations"),
	startLive: (mode: Mode, signal: Signal) =>
		request<Report>(`/live/investigations?mode=${mode}`, {
			method: "POST",
			headers: { "Content-Type": "application/json" },
			body: JSON.stringify(signal),
		}),
	level2Events: (id: string) =>
		request<Level2Event[]>(`/investigations/${id}/level2-events`),
	approvalPackages: () => request<ApprovalSummary[]>("/approval-packages"),
	workspace: async (id: string) => {
		if (!/^[a-f0-9-]{36}$/i.test(id))
			throw new Error("Investigation not found.");
		const base = `/investigations/${id}`;
		const report = await request<Report>(base);
		const [facts, trace, timeline] = await Promise.all([
			evidence(base),
			request<Trace>(`${base}/trace`),
			request<Event[]>(`${base}/timeline`),
		]);
		return { report: { ...report, timeline }, facts, trace };
	},
	full: (id: string, key: string) =>
		request<{ sanitized_content: string }>(
			`/investigations/${id}/evidence/${key}`,
		),
};
export function useLoad<T>(
	load: () => Promise<T>,
	key: string,
): { value?: T; error?: string } {
	const [result, set] = useState<{ key: string; value?: T; error?: string }>();
	useEffect(() => {
		let active = true;
		load()
			.then((value) => {
				if (active) set({ key, value });
			})
			.catch((e) => {
				if (active) set({ key, error: e.message });
			});
		return () => {
			active = false;
		};
	}, [key, load]);
	return result?.key === key ? result : {};
}
