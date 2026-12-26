import {
	createContext,
	lazy,
	Suspense,
	useContext,
	useEffect,
	useRef,
	useState,
} from "react";
import { Link, NavLink, useNavigate } from "react-router";
import {
	ChevronRight,
	Clock3,
	Copy,
	Database,
	Download,
	FileText,
	GitBranch,
	Layers,
	Lightbulb,
	Monitor,
	Printer,
	ScanSearch,
	Search,
	ShieldCheck,
	Wrench,
	Terminal,
	X,
} from "lucide-react";
import {
	api,
	ids,
	label,
	path,
	modes,
	stamp,
	unique,
	confidenceText,
	duration,
	resourceName,
	toolName,
	investigationTitle,
	findingSummary,
	presentText,
	observationPreview,
	utcMinute,
	evidenceSourceName,
	decisionSummary,
	observationFields,
	hypothesisStatus,
	type Summary,
	type Trace,
	type Evidence,
	type Report,
} from "./api";
import { Badge, Options } from "./pages";
import { download, markdown } from "./export";
import { Level2Overview, Level2Panel } from "./level2";
const Graph = lazy(() => import("./graph"));
const tabs = [
	["overview", "Overview", Layers],
	["workflow", "Workflow replay", Clock3],
	["evidence", "Evidence", Database],
	["timeline", "Timeline", Clock3],
	["dependencies", "Dependencies", GitBranch],
	["hypotheses", "Hypotheses", Lightbulb],
	["trace", "Investigation activity", Terminal],
	["remediation", "Remediation and review", Wrench],
] as const;
type Data = { report: Report; facts: Evidence[]; trace: Trace };
const Context = createContext<(Data & { open: (id: string) => void }) | null>(
	null,
);
export function useReport() {
	const ctx = useContext(Context);
	if (!ctx) throw Error("Missing report");
	return ctx;
}
export function Refs({ keys }: { keys: string[] }) {
	const { open, facts } = useReport();
	return (
		<div className="refs">
			{unique(keys).map((k) => {
				const fact = facts.find((item) => item.evidence_id === k);
				const index = facts.findIndex((item) => item.evidence_id === k);
				const name = fact
					? `Evidence ${String(index + 1).padStart(2, "0")} — ${evidenceSourceName(fact.source_type)} · ${resourceName(fact.resource_id)}`
					: "Evidence record";
				return (
					<button
						type="button"
						title={`Open ${name}`}
						key={k}
						onClick={() => open(k)}
					>
						<Database />
						{name}
					</button>
				);
			})}
		</div>
	);
}
function role(f: Evidence, r: Report) {
	if (ids(r.diagnosis.contradictory).includes(f.evidence_id))
		return "contradictory";
	if (ids(r.diagnosis.supporting_evidence).includes(f.evidence_id))
		return "supporting";
	return "context";
}
function bullets(lines: string[]) {
	return lines.length ? (
		<ul>
			{unique(lines).map((x) => (
				<li key={x}>{x}</li>
			))}
		</ul>
	) : (
		<p>No additional information was recorded.</p>
	);
}
function EvidenceDetail({
	item,
	close,
}: {
	item: Evidence;
	close: () => void;
}) {
	const { report: r, facts } = useReport();
	const dialog = useRef<HTMLDialogElement>(null);
	const [raw, set] = useState(
			item.content_truncated ? "" : item.sanitized_content,
		),
		[copied, copy] = useState("");
	useEffect(() => {
		dialog.current?.showModal();
		if (item.content_truncated)
			api
				.full(r.investigation_id, item.evidence_id)
				.then((res) => set(res.sanitized_content))
				.catch(() => set("Full observation unavailable."));
	}, [item, r.investigation_id]);
	const fields = observationFields(raw);
	const ordinal =
		facts.findIndex((fact) => fact.evidence_id === item.evidence_id) + 1;
	const observationText = fields
		.map(({ name, value }) => `${name}: ${value}`)
		.join("\n");
	const related = r.diagnosis.alternative_hypotheses.filter((h) =>
		[
			...h.supporting_evidence_ids,
			...h.contradictory_evidence_ids,
			...h.contextual_ids,
		].includes(item.evidence_id),
	);
	return (
		<dialog
			aria-label="Evidence detail"
			ref={dialog}
			onClose={close}
			className="stack"
		>
			<div className="between">
				<h2>
					<Database />
					{`Evidence ${String(ordinal).padStart(2, "0")} · ${evidenceSourceName(item.source_type)}`}
				</h2>
				<button
					type="button"
					className="icon"
					aria-label="Close evidence"
					onClick={() => dialog.current?.close()}
				>
					<X />
				</button>
			</div>
			<div className="row">
				<Badge value={role(item, r)} />
				<span>
					{item.redaction_applied ? "Masking applied" : "Sanitized record"}
				</span>
			</div>
			<div className="between">
				<h3>Sanitized observation</h3>
				<button
					type="button"
					disabled={!raw}
					onClick={() =>
						navigator.clipboard
							.writeText(observationText)
							.then(() => copy("Copied"))
							.catch(() => copy("Select text to copy"))
					}
				>
					<Copy />
					{copied || "Copy"}
				</button>
			</div>
			<dl className="observation-fields">
				{fields.map(({ name, value }) => (
					<div key={name}>
						<dt>{name}</dt>
						<dd>{value}</dd>
					</div>
				))}
			</dl>
			<dl>
				{[
					["Resource", resourceName(item.resource_id)],
					["Source", evidenceSourceName(item.source_type)],
					["Event", stamp(item.event_timestamp)],
					["Retrieved", stamp(item.retrieved_at)],
					["Tool", `${toolName(item.retrieval_tool)} · ${item.tool_version}`],
					...(item.ingestion ? [["Evidence origin", label(item.ingestion)]] : []),
					...(item.source_category ? [["Uploaded category", label(item.source_category)]] : []),
					...(item.source_file ? [["Source file", presentText(item.source_file)]] : []),
					...(item.record_reference !== null && item.record_reference !== undefined
						? [["Record reference", String(item.record_reference)]]
						: []),
				].map(([k, v]) => (
					<div key={k}>
						<dt>{k}</dt>
						<dd>{v}</dd>
					</div>
				))}
			</dl>
			<h3>Related hypotheses</h3>
			{bullets(related.map((h) => presentText(h.description)))}
		</dialog>
	);
}
function SummaryView() {
	const { report: r, facts } = useReport(),
		d = r.diagnosis,
		alarm = r.incident_status === "false_alarm";
	const chain = d.causal_chain
		.map((id) => d.causal_claims.find((c) => c.claim_id === id))
		.filter((c) => c !== undefined);
	const healthy = facts.find((fact) =>
		fact.resource_id === r.original_signal.resource_id &&
		fact.event_timestamp &&
		new Date(fact.event_timestamp).valueOf() < new Date(r.original_signal.timestamp).valueOf() &&
		/\b(?:healthy|success|succeeded|ok|available|passed)\b/i.test(fact.sanitized_content),
	);
	const failing = healthy && facts.find((fact) =>
		fact.resource_id === healthy.resource_id && fact.event_timestamp &&
		new Date(fact.event_timestamp).valueOf() > new Date(healthy.event_timestamp || "").valueOf() &&
		/\b(?:failed|failure|error|unhealthy|down)\b/i.test(fact.sanitized_content),
	);
	const explicitState = (fact: Evidence) => {
		try {
			const parsed: unknown = JSON.parse(fact.sanitized_content);
			if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) return "";
			const status = (parsed as Record<string, unknown>).status;
			return typeof status === "string" ? status.toLowerCase() : "";
		} catch {
			return "";
		}
	};
	return (
		<div className="columns">
			<div className="stack">
				<section
					className={
						"panel finding " +
						(d.root_cause_description
							? "verified"
							: alarm
								? "false_alarm"
								: "inconclusive")
					}
				>
					<div className="row">
						<ShieldCheck />
						<h2>
							{alarm
								? "False alarm"
								: d.root_cause_description
									? "Verified root cause"
									: "Root cause undetermined"}
						</h2>
					</div>
					<strong>
						{alarm
							? "No incident established"
							: presentText(d.root_cause_description) ||
								presentText(d.unresolved_cause) ||
								"Insufficient evidence"}
					</strong>
					{!d.root_cause_description && <p>{presentText(findingSummary(r))}</p>}
					{r.assessment?.severity_rationale && (
						<details className="severity-detail">
							<summary>Severity rationale</summary>
							<p>{presentText(r.assessment.severity_rationale)}</p>
						</details>
					)}
					{d.proximate_cause && (
						<>
							<h3>Immediate cause</h3>
							<p>{presentText(d.proximate_cause)}</p>
						</>
					)}
					<Refs keys={ids(d.supporting_evidence)} />
					{d.contradictory.length > 0 && (
						<>
							<h3>Counterevidence</h3>
							<Refs keys={ids(d.contradictory)} />
						</>
					)}
					{alarm && d.contradictory.length > 0 && (
						<>
							<h3>Observations that countered the alert</h3>
							{bullets(
								facts
									.filter((fact) =>
										ids(d.contradictory).includes(fact.evidence_id),
									)
									.map((fact) => observationPreview(fact.sanitized_content)),
							)}
							<Refs keys={ids(d.contradictory)} />
						</>
					)}
				</section>
				<Level2Overview
					investigationId={r.investigation_id}
					rootCauseVerified={!!d.root_cause_description}
					falseAlarm={alarm}
				/>
				<details className="panel causal-disclosure">
					<summary>
						<span><GitBranch /> Causal evidence chain</span>
						<small>{chain.filter((c) => c.verification_status === "verified").length} verified claims</small>
					</summary>
					<div className="stack">
					{chain.length ? (
						chain.map((c) => (
							<div className="claim causal" key={c.claim_id}>
								<div className="between">
									<b>{label(c.role)}</b>
									<Badge value={c.verification_status} />
								</div>
								<p>{presentText(c.description)}</p>
								<code>
									{resourceName(c.source_resource)} ·{" "}
									{label(c.relationship?.replaceAll("->", "to"))}
								</code>
								{ids(c.supporting_evidence).map((key) => {
									const fact = facts.find((f) => f.evidence_id === key);
									return (
										<div key={key} className="row eventref">
											<Refs keys={[key]} />
											<span>{label(fact?.source_type)}</span>
											<small>{stamp(fact?.event_timestamp)}</small>
										</div>
									);
								})}
							</div>
						))
					) : (
						<p>No causal link was verified for this signal.</p>
					)}
					</div>
				</details>
				<details className="panel stack signal-disclosure">
					<summary>Original signal and contributing context</summary>
					<h2>
						<ScanSearch />
						Original signal
					</h2>
					<p>{r.original_signal.message}</p>
					<small>
						{label(r.original_signal.source)} ·{" "}
						{stamp(r.original_signal.timestamp)}
					</small>
					<h3>Affected resources</h3>
					{bullets(d.affected_resources.map(resourceName))}
					<h3>Contributing conditions & downstream symptoms</h3>
					{bullets([
						...d.contributing_conditions,
						...d.causal_claims
							.filter((c) => c.role === "downstream_symptom")
							.map((c) => presentText(c.description)),
					])}
				</details>
			</div>
			<div className="stack">
				<section className="panel stack">
					<div className="between">
						<h2>
							{alarm
								? "Incident classification confidence"
								: "Root cause confidence"}
						</h2>
						<span className="badge blue">{label(d.confidence.level)}</span>
					</div>
					<p>{confidenceText(d.confidence.rationale)}</p>
					{alarm && <small>Root cause confidence: Not applicable.</small>}
					{d.confidence.uncertainty && (
						<small>
							{d.confidence.uncertainty.includes("Ordinal assessment")
								? "Confidence reflects the strength of available evidence."
								: d.confidence.uncertainty}
						</small>
					)}
					<h3>Originating resource</h3>
					<p>{resourceName(d.originating_resource)}</p>
				</section>
				{r.missing_evidence.length > 0 && <details className="panel stack">
					<summary>Missing evidence <span className="muted">{r.missing_evidence.length} items</span></summary>
					{bullets(r.missing_evidence.map((item) => item.replace(/\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:?\d{2})/g, (value) => {
						const date = new Date(value);
						return Number.isNaN(date.valueOf()) ? value : new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" }).format(date);
					})))}
				</details>}
				<section className="panel stack reasoning-provenance">
					<div className="between">
						<h2><Monitor /> Reasoning provenance</h2>
						<span className="badge blue">{modes[r.execution.reasoning_mode]}</span>
					</div>
					<p>Requested mode for this investigation. Recorded events show what contributed to the result.</p>
					<dl className="provenance-facts">
						<div><dt>Model requests</dt><dd>{r.execution.usage.model_calls}</dd></div>
						<div><dt>Accepted responses</dt><dd>{r.execution.reasoning_events.filter((event) => event.status === "succeeded").length}</dd></div>
						<div><dt>Rejected or failed</dt><dd>{r.execution.reasoning_events.filter((event) => event.status !== "succeeded" && event.status !== "pending").length}</dd></div>
						<div><dt>Deterministic fallback</dt><dd>{r.execution.reasoning_events.some((event) => event.fallback) ? "Recorded" : "Not recorded"}</dd></div>
					</dl>
					<p className="provenance-contribution">
						{r.execution.reasoning_events.some((event) => event.status === "succeeded")
							? "A structured model response was accepted. See Investigation activity for its recorded decisions and evidence references."
							: r.execution.reasoning_events.some((event) => event.fallback)
								? "No model response was accepted. Deterministic reasoning produced the final diagnosis after a recorded fallback."
								: "No model response contributed. Deterministic reasoning produced the final diagnosis."}
					</p>
				</section>
				{healthy && failing && <details className="panel stack">
					<summary>Comparison with earlier healthy state</summary>
					{healthy && failing ? (
						<>
							<p>
								For {resourceName(healthy.resource_id)}, an earlier{" "}
								{evidenceSourceName(healthy.source_type).toLowerCase()} record
								explicitly reported “{explicitState(healthy)}”; a later record
								reported “{explicitState(failing)}”. This is a recorded
								difference and does not establish causation.
							</p>
							<Refs keys={[healthy.evidence_id, failing.evidence_id]} />
						</>
					) : (
						<p>No comparable healthy execution was available.</p>
					)}
				</details>}
				{d.alternative_hypotheses.length > 0 && <details className="panel stack">
					<summary>Alternative explanations <span className="muted">{d.alternative_hypotheses.length}</span></summary>
					{bullets(d.alternative_hypotheses.map((h) => h.description))}
					<Link to={path(r.investigation_id, "hypotheses")}>
						Review hypotheses <ChevronRight />
					</Link>
				</details>}
			</div>
		</div>
	);
}
function EvidenceList() {
	const { report: r, facts, open } = useReport();
	const [source, s] = useState(""),
		[resource, res] = useState(""),
		[query, q] = useState(""),
		[assoc, a] = useState(""),
		[time, t] = useState("");
	const filtered = facts.filter(
		(f) =>
			(!source || source === f.source_type) &&
			(!resource || resource === f.resource_id) &&
			(!assoc || assoc === role(f, r)) &&
			(!time || utcMinute(f.event_timestamp) === time) &&
			[f.evidence_id, f.sanitized_content, f.retrieval_tool]
				.join(" ")
				.toLowerCase()
				.includes(query.toLowerCase()),
	);
	return (
		<>
			<div className="filters">
				<label className="search">
					<Search />
					<input
						type="search"
						placeholder="Search source, tool or observation"
						aria-label="Search evidence"
						value={query}
						onChange={(e) => q(e.target.value)}
					/>
				</label>
				<Options
					name="sources"
					values={facts.map((f) => f.source_type)}
					value={source}
					set={s}
				/>
				<Options
					name="resources"
					values={facts.map((f) => f.resource_id)}
					value={resource}
					set={res}
				/>
				<Options
					name="roles"
					values={facts.map((f) => role(f, r))}
					value={assoc}
					set={a}
				/>
				<input
					aria-label="Event minute UTC"
					type="datetime-local"
					title="Filter event minute in UTC"
					value={time}
					onChange={(e) => t(e.target.value)}
				/>
			</div>
			<div className="panel flush">
				<div className="inset between">
					<h2>Evidence explorer</h2>
					<small>{filtered.length} records</small>
				</div>
				{filtered.length ? (
					<div className="scroll">
						<table>
							<thead>
								<tr>
									{[
										"Evidence",
										"Source",
										"Resource",
										"Event · UTC",
										"Observation preview",
										"Tool",
									].map((h) => (
										<th key={h}>{h}</th>
									))}
								</tr>
							</thead>
							<tbody>
								{filtered.map((f) => (
									<tr key={f.evidence_id}>
										<td>
											<button
												type="button"
												className="link"
												onClick={() => open(f.evidence_id)}
											>
												{`Evidence ${String(facts.indexOf(f) + 1).padStart(2, "0")}`}
											</button>
										</td>
										<td>{evidenceSourceName(f.source_type)}</td>
										<td>{resourceName(f.resource_id)}</td>
						<td>{stamp(f.event_timestamp)}</td>
										<td className="preview">
											{observationPreview(f.sanitized_content)}
										</td>
										<td>{toolName(f.retrieval_tool)}</td>
									</tr>
								))}
							</tbody>
						</table>
					</div>
				) : (
					<p className="inset">
						{facts.length
							? "No records match these filters."
							: "No evidence was retrieved."}
					</p>
				)}
			</div>
		</>
	);
}
function Timeline() {
	const { report: r } = useReport(),
		[kind, set] = useState(""),
		[resource, choose] = useState("");
	const events = r.timeline.filter(
		(e) =>
			(!kind || e.kind === kind) && (!resource || resource === e.resource_id),
	);
	return (
		<section className="panel stack">
			<div className="between">
				<h2>
					<Clock3 />
					Recorded replay
				</h2>
				<div className="filters">
					<Options
						name="events"
						values={r.timeline.map((e) => e.kind)}
						value={kind}
						set={set}
					/>
					<Options
						name="resources"
						values={r.timeline.map((e) => e.resource_id).filter(Boolean)}
						value={resource}
						set={choose}
					/>
				</div>
			</div>
			<p>
				Event and collection times are shown in UTC. Sequence alone cannot
				establish a cause.
			</p>
			{!events.length && <p>No matching events.</p>}
			{events.map((e) => (
				<div className="event" key={e.event_id}>
					<div>
						<code>{stamp(e.timestamp)}</code>
						<small>{label(e.clock)} time</small>
					</div>
					<div className="stack">
						<div className="row">
							<b>
								{label(e.kind)} · {resourceName(e.resource_id)}
							</b>
							<Badge value={e.status} />
						</div>
						<span>{presentText(e.description)}</span>
						{e.timestamp_uncertainty_note && (
							<small>{presentText(e.timestamp_uncertainty_note)}</small>
						)}
						<small>
							{label(e.source)}
							{e.collected ? ` · Collected ${stamp(e.collected)}` : ""}
						</small>
						<Refs keys={ids(e.evidence_references)} />
						{r.diagnosis.causal_claims
							.filter(
								(c) =>
									c.verification_status === "verified" &&
									ids(c.supporting_evidence).includes(e.event_id),
							)
							.map((c) => (
								<Link key={c.claim_id} to={path(r.investigation_id)}>
									{c.relationship} ↗
								</Link>
							))}
					</div>
				</div>
			))}
		</section>
	);
}
function WorkflowReplay() {
	const { report: r, trace } = useReport();
	const [level2Events, setLevel2Events] = useState(trace.level2_events || []);
	const [level2Error, setLevel2Error] = useState("");
	const [index, setIndex] = useState(0),
		[playing, setPlaying] = useState(false),
		[speed, setSpeed] = useState(1);
	useEffect(() => {
		let active = true;
		api.level2Events(r.investigation_id)
			.then((events) => {
				if (active) setLevel2Events(events);
			})
			.catch(() => {
				if (active) setLevel2Error("Recorded Level 2 events could not be loaded.");
			});
		return () => {
			active = false;
		};
	}, [r.investigation_id]);
	type PhaseId =
		| "signal"
		| "evidence"
		| "hypotheses"
		| "diagnosis"
		| "remediation"
		| "risk"
		| "validation"
		| "package"
		| "review";
	type Stage = {
		id: string;
		phase: PhaseId;
		name: string;
		explanation: string;
		status: string;
		evidence: string[];
		sequence: number;
		time: string | null;
	};
	const level2Phase: Record<
		import("./api").Level2Event["stage"],
		PhaseId
	> = {
		eligibility_assessed: "remediation",
		remediation_proposed: "remediation",
		risk_assessed: "risk",
		impact_assessed: "risk",
		validation_planned: "validation",
		rollback_planned: "validation",
		safety_checked: "remediation",
		package_generated: "package",
		awaiting_human_review: "review",
		human_approved: "review",
		human_rejected: "review",
		revision_requested: "review",
	};
	const phases: { id: PhaseId; name: string }[] = [
		{ id: "signal", name: "Signal and detection" },
		{ id: "evidence", name: "Evidence investigation" },
		{ id: "hypotheses", name: "Hypothesis evaluation" },
		{ id: "diagnosis", name: "Root cause diagnosis" },
		{ id: "remediation", name: "Remediation planning" },
		{ id: "risk", name: "Risk and impact assessment" },
		{ id: "validation", name: "Validation and rollback" },
		{ id: "package", name: "Approval package" },
		{ id: "review", name: "Human decision boundary" },
	];
	const stages: Stage[] = [
		{
			id: "signal-received",
			phase: "signal",
			name: "Signal received",
			explanation: `${label(r.original_signal.source)} reported a signal for ${resourceName(r.original_signal.resource_id)}.`,
			status: "recorded",
			evidence: [],
			sequence: 0,
			time: r.original_signal.timestamp,
		},
		...trace.calls.flatMap((call, i) => {
			const step = r.execution.steps.find(
				(item) => item.call_id === call.tool_call_id,
			);
			return [
				...(step
					? [
							{
								id: `tool-selection-${call.tool_call_id}`,
								phase: "evidence" as const,
								name: "Tool selection",
								explanation: decisionSummary(step.selection_summary),
								status: step.selection_method,
								evidence: [],
								sequence: step.sequence - 0.1,
								time: call.started_at,
							},
						]
					: []),
				{
					id: `tool-call-${call.tool_call_id}`,
					phase: "evidence" as const,
					name: i === 0 ? "Evidence discovery" : "Evidence retrieval",
					explanation: `${toolName(call.tool_name)} for ${resourceName(call.resource_id)}. Status: ${label(call.execution_status)}.`,
					status: call.execution_status,
					evidence: ids(call.retrieved_evidence),
					sequence: step?.sequence ?? i + 1,
					time: call.started_at,
				},
			];
		}),
		...r.execution.reasoning_events.map((event) => ({
			id: `reasoning-${event.request_id}`,
			phase: "hypotheses" as const,
			name: event.revisions.length
				? "Hypothesis evaluation and revision"
				: "Hypothesis evaluation",
			explanation: `${label(event.provider)} ${label(event.model_id)}: ${presentText(event.summary) || "No summary was recorded."} ${event.fallback ? "A fallback was recorded." : ""}`,
			status: event.status,
			evidence: event.evidence_ids,
			sequence: event.sequence,
			time: null,
		})),
		...(r.execution.hypothesis_events ?? []).map((event) => ({
			id: `hypothesis-${event.event_id}`,
			phase: "hypotheses" as const,
			name:
				event.kind === "no_candidate"
					? "No hypothesis candidate recorded"
					: `Hypothesis evaluated · ${label(event.failure_domain)}`,
			explanation: presentText(event.summary),
			status:
				event.kind === "no_candidate"
					? "No candidate"
					: `${label(event.status)} · ${label(event.confidence_level)} confidence`,
			evidence: [
				...event.supporting_evidence_ids,
				...event.contradictory_evidence_ids,
				...event.contextual_evidence_ids,
			],
			sequence: event.sequence,
			time: null,
		})),
		{
			id: "investigation-report",
			phase: "diagnosis",
			name: "Investigation finding recorded",
			explanation: `${label(r.incident_status)}. ${presentText(findingSummary(r))}`,
			status: r.incident_status,
			evidence: ids(r.diagnosis.supporting_evidence),
			sequence: 0,
			time: r.diagnosis.created,
		},
		...level2Events.map((event, i) => ({
			id: `level2-${event.event_id}`,
			phase: level2Phase[event.stage],
			name: {
				eligibility_assessed: "Remediation eligibility assessed",
				remediation_proposed: "Remediation proposed",
				risk_assessed: "Remediation risk assessed",
				impact_assessed: "Change impact assessed",
				validation_planned: "Validation plan recorded",
				rollback_planned: "Rollback plan recorded",
				safety_checked: "Safety checks completed",
				package_generated: "Approval package generated",
				awaiting_human_review: "Awaiting human review",
				human_approved: "Human approved recommendation",
				human_rejected: "Human rejected recommendation",
				revision_requested: "Human requested revision",
			}[event.stage],
			explanation: `${event.actor === "human" ? "Human review decision" : "Recorded Level 2 event"}: ${event.summary}`,
			status: event.actor === "human" ? "Human decision recorded" : event.stage,
			evidence: [],
			sequence: i,
			time: event.occurred_at,
		})),
	];
	const orderedStages = phases.flatMap((phase) => {
		const phaseStages = stages.filter((stage) => stage.phase === phase.id);
		if (phase.id === "review")
			phaseStages.sort((a, b) => {
				const left = a.time ? Date.parse(a.time) : 0;
				const right = b.time ? Date.parse(b.time) : 0;
				return left - right || a.sequence - b.sequence;
			});
		else phaseStages.sort((a, b) => a.sequence - b.sequence);
		return phaseStages;
	});
	const safeIndex = Math.min(index, orderedStages.length - 1);
	const active = orderedStages[safeIndex];
	useEffect(() => {
		if (!playing) return;
		const timer = window.setTimeout(() => {
			if (index >= orderedStages.length - 1) setPlaying(false);
			else setIndex(index + 1);
		}, 1800 / speed);
		return () => window.clearTimeout(timer);
	}, [playing, index, speed, orderedStages.length]);
	return (
		<div className="stack">
			<section className="panel stack">
				<div className="between">
					<h2>
						<Clock3 /> Recorded investigation replay
					</h2>
					<Badge value={r.execution.reasoning_mode} />
				</div>
				<p>
					This replay reads persisted investigation records. It does not run
					tools or request a model.
				</p>
				{level2Error && <p role="alert" className="warning">{level2Error}</p>}
				<div
					className="workflow-phases"
					role="group"
					aria-label="Recorded investigation phases"
				>
					{phases.filter((phase) => orderedStages.some((stage) => stage.phase === phase.id)).map((phase) => {
						const phaseStages = orderedStages.filter(
							(stage) => stage.phase === phase.id,
						);
						return (
							<section className="workflow-phase" key={phase.id}>
								<div className="between workflow-phase-heading">
									<h3>{phase.name}</h3>
									<span>{phaseStages.length} recorded</span>
								</div>
								{phaseStages.length ? (
									<ol className="workflow-steps">
										{phaseStages.map((stage) => {
										const stageIndex = orderedStages.indexOf(stage);
										return (
											<li key={stage.id}>
												<button
													type="button"
													className={`workflow-step ${stageIndex === safeIndex ? "selected" : ""}`}
													onClick={() => {
														setPlaying(false);
														setIndex(stageIndex);
													}}
													aria-current={stageIndex === safeIndex ? "step" : undefined}
												>
													<span>{stageIndex + 1}</span>
													<b>{stage.name}</b>
													<small>{label(stage.status)}</small>
												</button>
											</li>
										);
									})}
									</ol>
								) : null}
							</section>
						);
					})}
				</div>
				<div
					className="workflow-progress"
					role="progressbar"
					aria-label="Replay progress"
					aria-valuemin={1}
					aria-valuemax={orderedStages.length}
					aria-valuenow={safeIndex + 1}
				>
					<span style={{ width: `${((safeIndex + 1) / orderedStages.length) * 100}%` }} />
				</div>
				<div className="row replay-controls">
					<button
						type="button"
						onClick={() => {
							setPlaying(false);
							setIndex(0);
						}}
					>
						Restart
					</button>
					<button
						type="button"
						disabled={index === 0}
						onClick={() => {
							setPlaying(false);
							setIndex(index - 1);
						}}
					>
						Previous step
					</button>
					<button
						type="button"
						className="primary"
						onClick={() => {
						if (safeIndex === orderedStages.length - 1) setIndex(0);
							setPlaying(!playing);
						}}
					>
						{playing ? "Pause" : "Play"}
					</button>
					<button
						type="button"
						disabled={safeIndex >= orderedStages.length - 1}
						onClick={() => {
							setPlaying(false);
							setIndex(Math.min(safeIndex + 1, orderedStages.length - 1));
						}}
					>
						Next step
					</button>
					<label>
						Playback speed{" "}
						<select
							aria-label="Playback speed"
							value={speed}
							onChange={(e) => setSpeed(Number(e.target.value))}
						>
							<option value={0.5}>0.5×</option>
							<option value={1}>1×</option>
							<option value={2}>2×</option>
						</select>
					</label>
				</div>
			</section>
			<section className="panel stack">
				<h2>{active?.name ?? "No replay event"}</h2>
				<p>{active?.explanation ?? "No recorded workflow event is available."}</p>
				{active?.time && <small>{stamp(active.time)}</small>}
				<h3>Related evidence</h3>
				{active?.evidence.length ? (
					<Refs keys={active.evidence} />
				) : (
					<p>No evidence reference was recorded for this step.</p>
				)}
			</section>
			<section className="panel stack">
				<h2>Coverage and recording limits</h2>
				<p>
					{trace.calls.length} tool calls and{" "}
					{r.execution.reasoning_events.length} model reasoning events were
					recorded. Stages without a corresponding record are not presented as
					executed.
				</p>
				{r.missing_evidence.length > 0 && (
					<>
						<h3>Known evidence gaps</h3>
						{bullets(r.missing_evidence.map(presentText))}
					</>
				)}
			</section>
		</div>
	);
}
function Hypotheses() {
	const { report: r } = useReport(),
		hs = r.diagnosis.alternative_hypotheses;
	return (
		<div className="stack">
			<p>
				These explanations are evaluated against retrieved evidence. Support
				alone does not verify a cause.
			</p>
			{!hs.length && (
				<div className="panel">No competing explanation was generated.</div>
			)}
			{hs.map((h) => (
				<div className="panel stack" key={h.hypothesis_id}>
					<div className="between">
						<h2>
							<Lightbulb />
							{label(h.proposed_failure_domain)}
						</h2>
						<Badge value={hypothesisStatus(h.status)} />
					</div>
					<b>{presentText(h.description)}</b>
					<p>{confidenceText(presentText(h.confidence.rationale))}</p>
					{[
						["Supporting", h.supporting_evidence_ids],
						["Contradictory", h.contradictory_evidence_ids],
						["Context", h.contextual_ids],
					].map(([name, keys]) => (
						<div key={String(name)} className="row">
							{name}{" "}
							{keys.length ? (
								<Refs keys={keys as string[]} />
							) : (
								<small>None</small>
							)}
						</div>
					))}
					<h3>Evidence requested</h3>
					{bullets(h.required_additional_evidence.map(presentText))}
					{r.execution.reasoning_events.map((ev) =>
						ev.revisions
							.filter((v) => v.hypothesis_id === h.hypothesis_id)
							.map((v) => (
								<div key={ev.request_id}>
									Revision {ev.sequence} · {label(v.status)}
									<Refs
										keys={[
											...v.supporting_evidence_ids,
											...v.contradictory_evidence_ids,
											...v.contextual_evidence_ids,
										]}
									/>
								</div>
							)),
					)}
				</div>
			))}
		</div>
	);
}
function TraceView() {
	const { trace, report: r } = useReport(),
		cp = trace.execution,
		u = cp.usage;
	return (
		<div className="stack">
			<section className="panel stack">
				<h2>
					<Terminal /> Recorded decisions
				</h2>
				<div className="row">
					<code>{u.tool_calls} tool calls</code>
					<code>{u.model_calls} model attempts</code>
					<code>
						{u.token_usage} reported + {u.estimated_token_usage} estimated
						tokens
					</code>
					<code>{duration(r.execution_duration_ms)}</code>
				</div>
				{bullets(trace.decision_summaries.map(presentText))}
				<p>
					Stop reason · {label(cp.reason)} / {label(cp.outcome)}
				</p>
			</section>
			<section className="panel stack">
				<h2>Tool activity</h2>
				{trace.calls.map((c) => {
					const step = cp.steps.find((s) => s.call_id === c.tool_call_id);
					return (
						<div className="claim" key={c.tool_call_id}>
							<div className="between">
								<b>
									{toolName(c.tool_name)} · {resourceName(c.resource_id)}
								</b>
								<Badge value={c.execution_status} />
							</div>
							<p>
								{stamp(c.started_at)} · {duration(c.execution_duration_ms)} ·{" "}
								{presentText(step?.selection_summary) ||
									"Started during initial evidence discovery."}
							</p>
							{c.sanitized_error && <p>{presentText(c.sanitized_error)}</p>}
							<Refs keys={ids(c.retrieved_evidence)} />
						</div>
					);
				})}
			</section>
			<section className="panel stack">
				<h2>Model activity</h2>
				{!cp.reasoning_events.length && (
					<p>
						{cp.outcome === "completed"
							? "This investigation completed without AI model requests."
							: `This investigation ${label(cp.outcome)} without AI model requests. Stop reason: ${label(cp.reason || "unknown")}.`}
					</p>
				)}
				{cp.reasoning_events.map((ev) => (
					<div className="claim" key={ev.request_id}>
						<b>
							{label(ev.provider)} / {label(ev.model_id)} · {label(ev.status)}
							{ev.fallback ? " · Used fallback" : ""}
						</b>
						<p>
							{presentText(ev.summary)} · Token usage:{" "}
							{label(ev.usage_measurement)}
						</p>
						<Refs keys={ev.evidence_ids} />
						{ev.revisions.map((v) => {
							const hypothesis = r.diagnosis.alternative_hypotheses.find(
								(item) => item.hypothesis_id === v.hypothesis_id,
							);
							return (
								<p key={v.hypothesis_id}>
									Hypothesis:{" "}
									{presentText(hypothesis?.description) ||
										"Alternative explanation"}{" "}
									· {label(v.status)}
								</p>
							);
						})}
					</div>
				))}
			</section>
		</div>
	);
}
export function Workspace({
	report: r,
	facts,
	trace,
	rows,
	tab,
}: Data & { rows: Summary[]; tab: string }) {
	const nav = useNavigate();
	const [key, open] = useState(""),
		[menu, show] = useState(false);
	const item = facts.find((f) => f.evidence_id === key),
		id = r.investigation_id,
		d = r.diagnosis,
		cp = r.execution;
	const text = markdown(r, trace, facts);
	const title =
		investigationTitle({
			outcome: r.incident_status,
			domains: r.failure_domains,
		}) ||
		(r.incident_status === "false_alarm"
			? "False alarm"
			: "Unclassified signal");
	const safeName = `${
		title
			.toLowerCase()
			.replace(/[^a-z0-9]+/g, "-")
			.replace(/^-|-$/g, "") || "incident-report"
	}-${utcMinute(d.created).replace(/[-:]/g, "")}`;
	return (
		<Context.Provider value={{ report: r, facts, trace, open }}>
			<div className="heading">
				<div>
					<div className="row">
						<span>{resourceName(r.original_signal.resource_id)}</span>
						<ChevronRight />
						<select
							className="id"
							aria-label="Select investigation"
							value={id}
							onChange={(e) => nav(path(e.target.value, tab))}
						>
							{!rows.some((row) => row.investigation_id === id) && (
								<option value={id}>{title}</option>
							)}
							{rows.map((row) => (
								<option value={row.investigation_id} key={row.investigation_id}>
									{investigationTitle(row)} · {resourceName(row.resource)} ·{" "}
									{stamp(row.created)}
								</option>
							))}
						</select>
					</div>
					<h1>{title}</h1>
				</div>
				<div className="export">
					<button
						className="primary"
						type="button"
						aria-expanded={menu}
						onClick={() => show(!menu)}
					>
						<Download />
						Export
					</button>
					{menu && (
						<div className="panel stack">
							<button
								type="button"
								onClick={() => {
									download(`${safeName}.json`, JSON.stringify(r, null, 2));
									show(false);
								}}
							>
								<FileText />
								JSON report
							</button>
							<button
								type="button"
								onClick={() => {
									download(`${safeName}.md`, text);
									show(false);
								}}
							>
								<FileText />
								Markdown
							</button>
							<button
								type="button"
								onClick={() => {
									show(false);
									window.print();
								}}
							>
								<Printer />
								Print report
							</button>
						</div>
					)}
				</div>
			</div>
			<div className="summary row">
				<Badge value={r.incident_status} />
				<span className={`tone ${r.severity}`}>
					{label(r.severity)} severity
				</span>
				<span>
					Root cause confidence:{" "}
					{r.incident_status === "false_alarm"
						? "Not applicable"
						: label((d.root_cause_confidence || d.confidence).level)}
				</span>
				<span>
					<Monitor />
					{modes[cp.reasoning_mode]}
				</span>
				<span>{duration(r.execution_duration_ms)}</span>
				<span>{stamp(d.created)}</span>
			</div>
			{(cp.outcome === "interrupted" ||
				/budget|deadline|provider|timeout/.test(cp.reason)) && (
				<div className="warning" role="alert">
					Investigation stopped · {label(cp.reason)}. Evidence may be
					incomplete.
				</div>
			)}
			<div className="tabs">
				{tabs.map(([k, name, Icon]) => (
					<NavLink end key={k} to={path(id, k)}>
						<Icon />
						{name}
						{k === "evidence" && <code>{facts.length}</code>}
					</NavLink>
				))}
			</div>
			{{
				overview: <SummaryView />,
				workflow: <WorkflowReplay />,
				evidence: <EvidenceList />,
				timeline: <Timeline />,
				dependencies: (
					<Suspense fallback={<p>Loading topology…</p>}>
						<Graph />
					</Suspense>
				),
				hypotheses: <Hypotheses />,
				trace: <TraceView />,
				remediation: <Level2Panel investigationId={id} onOpenEvidence={open} />,
			}[tab] || <Link to={path(id)}>Open overview</Link>}
			{item && <EvidenceDetail item={item} close={() => open("")} />}
			<pre className="print">{text}</pre>
		</Context.Provider>
	);
}
