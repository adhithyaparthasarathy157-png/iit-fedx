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
	Terminal,
	X,
} from "lucide-react";
import {
	api,
	ids,
	label,
	short,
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
	type Summary,
	type Trace,
	type Evidence,
	type Report,
} from "./api";
import { Badge, Options } from "./pages";
import { download, markdown } from "./export";
const Graph = lazy(() => import("./graph"));
const tabs = [
	["overview", "Overview", Layers],
	["evidence", "Evidence", Database],
	["timeline", "Timeline", Clock3],
	["dependencies", "Dependencies", GitBranch],
	["hypotheses", "Hypotheses", Lightbulb],
	["trace", "Investigation trace", Terminal],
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
	const { report: r } = useReport();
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
	let pretty = raw;
	try {
		pretty = JSON.stringify(JSON.parse(raw), null, 2);
	} catch {
		pretty = raw;
	}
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
					Evidence detail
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
			<code>{item.evidence_id}</code>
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
							.writeText(pretty)
							.then(() => copy("Copied"))
							.catch(() => copy("Select text to copy"))
					}
				>
					<Copy />
					{copied || "Copy"}
				</button>
			</div>
			<pre>{pretty || "Retrieving observation…"}</pre>
			<dl>
				{[
					["Resource", resourceName(item.resource_id)],
					["Source", evidenceSourceName(item.source_type)],
					["Event", stamp(item.event_timestamp)],
					["Retrieved", stamp(item.retrieved_at)],
					["Tool", `${toolName(item.retrieval_tool)} · ${item.tool_version}`],
					["Tool call", item.tool_call_id],
					["Investigation", r.investigation_id],
					["SHA-256", item.content_integrity_hash],
				].map(([k, v]) => (
					<div key={k}>
						<dt>{k}</dt>
						<dd>{v}</dd>
					</div>
				))}
			</dl>
			<h3>Related hypotheses</h3>
			{bullets(related.map((h) => h.description))}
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
					<p>{presentText(findingSummary(r))}</p>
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
				</section>
				<section className="panel stack">
					<div className="between">
						<h2>
							<GitBranch />
							Causal chain
						</h2>
						<small>
							{chain.filter((c) => c.verification_status === "verified").length}{" "}
							verified
						</small>
					</div>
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
				</section>
				<section className="panel stack">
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
				</section>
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
				<section className="panel stack">
					<h2>Missing evidence</h2>
					{bullets(r.missing_evidence)}
				</section>
				<section className="panel stack">
					<h2>Alternative explanations</h2>
					{bullets(d.alternative_hypotheses.map((h) => h.description))}
					<Link to={path(r.investigation_id, "hypotheses")}>
						Review hypotheses <ChevronRight />
					</Link>
				</section>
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
						placeholder="Search ID, tool or observation"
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
										<td>{stamp(f.event_timestamp).slice(0, 19)}</td>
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
						<Badge value={h.status} />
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
					<p>This investigation completed without AI model requests.</p>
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
	return (
		<Context.Provider value={{ report: r, facts, trace, open }}>
			<div className="heading">
				<div>
					<div className="row">
						<span>{resourceName(r.original_signal.resource_id)}</span>
						<ChevronRight />
						<select
							className="id"
							title={id}
							aria-label="Select investigation"
							value={id}
							onChange={(e) => nav(path(e.target.value, tab))}
						>
							{!rows.some((row) => row.investigation_id === id) && (
								<option value={id}>{short(id)}</option>
							)}
							{rows.map((row) => (
								<option value={row.investigation_id} key={row.investigation_id}>
									{short(row.investigation_id)} · {resourceName(row.resource)}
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
									download(
										`${r.investigation_id}.json`,
										JSON.stringify(r, null, 2),
									);
									show(false);
								}}
							>
								<FileText />
								JSON report
							</button>
							<button
								type="button"
								onClick={() => {
									download(`${id}.md`, text);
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
						: label(d.confidence.level)}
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
				evidence: <EvidenceList />,
				timeline: <Timeline />,
				dependencies: (
					<Suspense fallback={<p>Loading topology…</p>}>
						<Graph />
					</Suspense>
				),
				hypotheses: <Hypotheses />,
				trace: <TraceView />,
			}[tab] || <Link to={path(id)}>Open overview</Link>}
			{item && <EvidenceDetail item={item} close={() => open("")} />}
			<pre className="print">{text}</pre>
		</Context.Provider>
	);
}
