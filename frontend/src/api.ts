import { useEffect, useState } from "react";
export const brand = {
	name: "NEXUS",
	subtitle: "Incident Intelligence Platform",
};
export const modes = {
	offline_deterministic: "Offline deterministic",
	simulated_ai: "Simulated AI",
	ai_assisted: "AI-assisted",
};
export type Mode = keyof typeof modes;
export interface Runtime {
	resources: string[];
	demos: string[];
	ai_configured: boolean;
	catalog_available: boolean;
	provider: string;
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
};
export type Signal = {
	source: string;
	resource_id: string;
	timestamp: string;
	message: string;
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
	diagnosis: {
		created: string;
		root_cause_description: string | null;
		proximate_cause: string | null;
		originating_resource: string | null;
		unresolved_cause: string | null;
		confidence: Confidence;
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
	};
}
export function label(s?: string | null) {
	return s
		? s.charAt(0).toUpperCase() + s.slice(1).replaceAll("_", " ")
		: "Unknown";
}
export const stamp = (s?: string | null) =>
	s
		? `${new Date(s).toISOString().replace("T", " ").slice(0, 19)} UTC`
		: "Time unknown";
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
