import { useState, useEffect, useRef, useCallback, type FormEvent } from "react";
import { Link, useNavigate, useSearchParams } from "react-router";
import {
	Activity,
	ArrowRight,
	ArrowUpRight,
	Boxes,
	CheckCheck,
	ChevronRight,
	CircleHelp,
	Database,
	Cloud,
	FileSearch,
	GitBranch,
	KeyRound,
	ShieldAlert,
	Braces,
	LoaderCircle,
	RefreshCw,
	ScanSearch,
	Search,
	ShieldCheck,
	Siren,
	TriangleAlert,
} from "lucide-react";
import {
	api,
	label,
	modes,
	path,
	stamp,
	unique,
	resourceName,
	duration,
	investigationTitle,
	type Mode,
	type Summary,
	type Runtime,
	type Signal,
	type EvidenceUpload,
	type UploadCategory,
	type ApprovalSummary,
} from "./api";
const scenarios = [
	[
		"schema",
		"Shipment transformation",
		"A shipment query stopped producing results.",
		"Warehouse",
		Database,
		"blue",
	],
	[
		"upstream",
		"Pipeline interruption",
		"The latest publish task did not finish.",
		"Pipeline",
		GitBranch,
		"purple",
	],
	[
		"permission",
		"Service access",
		"A service request was refused.",
		"Service",
		KeyRound,
		"amber",
	],
	[
		"api",
		"Tracking API degradation",
		"Request errors rise across dependent services.",
		"API",
		Cloud,
		"red",
	],
	[
		"quality",
		"Customer data quality",
		"An import fails its required field checks.",
		"Quality",
		ShieldAlert,
		"amber",
	],
	[
		"deployment",
		"Routing deployment regression",
		"Priority route replay fails after a service revision.",
		"Release",
		Braces,
		"purple",
	],
	[
		"false-alarm",
		"Availability alert",
		"A monitor flagged a warehouse endpoint.",
		"Health probe",
		Activity,
		"green",
	],
	[
		"insufficient",
		"Quiet telemetry",
		"A worker signal arrived with limited context.",
		"Worker",
		FileSearch,
		"slate",
	],
] as const;
function Blueprint() {
	return (
		<svg viewBox="0 0 500 250" className="art" aria-hidden="true">
			<defs>
				<pattern id="grid" width="24" height="24" patternUnits="userSpaceOnUse">
					<circle cx="1" cy="1" r="1" fill="#547bbc" opacity=".48" />
				</pattern>
				<linearGradient id="stack" x2="1" y2=".5">
					<stop stopColor="#102e62" />
					<stop offset="1" stopColor="#154361" />
				</linearGradient>
			</defs>
			<rect width="500" height="250" fill="url(#grid)" />
			<g stroke="#4b92e4" fill="none">
				{[0, 1, 2].map((i) => (
					<path
						key={i}
						d={`M12 ${90 + i * 24}h81l84 47h146l83 -47h78`}
						opacity=".5"
						strokeDasharray={i === 1 ? "4 5" : ""}
					/>
				))}
			</g>
			{[2, 1, 0].map((i) => (
				<g
					key={i}
					transform={`translate(250 ${85 + i * 33})`}
					strokeLinejoin="round"
					stroke={["#77e1ff", "#3888fa", "#415caa"][i]}
					strokeWidth="1.6"
				>
					<path d="M-100 0v12L0 70l100-58V0" fill="#102754" />
					<path d="M-100 0 0-58 100 0 0 58Z" fill="url(#stack)" />
					<path d="M-76 0 0-44 76 0 0 44Z" fill="none" opacity=".45" />
					<path d="M56 38l22-13" strokeWidth="3" />
				</g>
			))}
			<path
				d="M201 85h25l10-13 14 32 14-45 11 26h24"
				fill="none"
				stroke="#8ff6ff"
				strokeLinejoin="round"
				strokeWidth="4"
			/>
			{[
				[93, 90],
				[93, 138],
				[406, 114],
				[406, 90],
			].map(([x, y]) => (
				<circle
					key={`${x}-${y}`}
					cx={x}
					cy={y}
					r="4"
					fill="#77cfff"
					stroke="#214978"
					strokeWidth="3"
				/>
			))}
		</svg>
	);
}
export function Badge({ value }: { value: string }) {
	return (
		<span className={`badge ${value}`}>
			<i />
			{label(value)}
		</span>
	);
}
function Options({
	name,
	values,
	value,
	set,
}: {
	name: string;
	values: string[];
	value: string;
	set: (s: string) => void;
}) {
	return (
		<select
			aria-label={name}
			value={value}
			onChange={(e) => set(e.target.value)}
		>
			<option value="">All {name}</option>
			{unique(values).map((x) => (
				<option key={x} value={x}>
					{name.toLowerCase().includes("resource") ? resourceName(x) : label(x)}
				</option>
			))}
		</select>
	);
}
export { Options };
export function Overview({
	rows,
	history,
	refresh,
}: {
	rows: Summary[];
	history: boolean;
	refresh: () => void;
}) {
	const [query, q] = useState(""),
		[outcome, o] = useState(""),
		[severity, s] = useState(""),
		[domain, d] = useState(""),
		[page, p] = useState(0),
		[order, sort] = useState("Newest");
	const [params] = useSearchParams();
	const [packages, setPackages] = useState<ApprovalSummary[] | null>(null);
	const [packageError, setPackageError] = useState(false);
	const [packageRefresh, reloadPackages] = useState(0);
	useEffect(() => {
		if (history) return;
		let active = true;
		setPackageError(false);
		api
			.approvalPackages()
			.then((next) => {
				if (active) setPackages(next);
			})
			.catch(() => {
				if (active) setPackageError(true);
			});
		return () => {
			active = false;
		};
	}, [history, packageRefresh]);
	const filtered = rows.filter(
		(r) =>
			(!outcome || outcome === r.outcome) &&
			(!severity || severity === r.severity) &&
			(!domain || r.domains.includes(domain)) &&
			[r.resource, r.investigation_id, ...r.domains]
				.join(" ")
				.toLowerCase()
				.includes(query.toLowerCase()),
	);
	if (order === "Oldest") filtered.reverse();
	const total = rows.length;
	const counts = ["confirmed", "false_alarm", "inconclusive"].map(
		(status) => rows.filter((r) => r.outcome === status).length,
	);
	const metrics = [
		["Investigations", total, Boxes, "blue"],
		["Confirmed", counts[0], Siren, "red"],
		["False alarms", counts[1], CheckCheck, "green"],
		["Inconclusive", counts[2], CircleHelp, "amber"],
	] as const;
	const priorityCount = rows.filter(
		(row) => row.severity === "critical" || row.severity === "high",
	).length;
	const priorityRows = rows
		.filter((row) => row.severity === "critical" || row.severity === "high")
		.sort((left, right) => {
			const severityRank = (value: string) => value === "critical" ? 0 : 1;
			return severityRank(left.severity) - severityRank(right.severity)
				|| right.created.localeCompare(left.created);
		})
		.slice(0, 4);
	const list = history
		? filtered.slice(page * 10, page * 10 + 10)
		: rows.slice(0, 6);
	const latestPackages = [...(packages || [])]
		.sort((left, right) => right.version - left.version)
		.filter(
			(item, index, all) =>
				all.findIndex(
					(candidate) =>
						candidate.investigation_id === item.investigation_id,
				) === index,
		)
	function bars(items: string[]) {
		const entries = unique(items)
			.map((k) => ({ key: k, n: items.filter((i) => i === k).length }))
			.sort((a, b) => b.n - a.n);
		return entries.map(({ key, n }) => (
			<div className="bar" key={key}>
				<div className="between">
					<span>{label(key)}</span>
					<code>{n}</code>
				</div>
				<div>
					<div
						className={`fill ${key}`}
						style={{ width: `${(n / total) * 100}%` }}
					/>
				</div>
			</div>
		));
	}
	return (
		<>
			<div className="heading">
				<div>
					<h1>{history ? "Investigation history" : "Dashboard"}</h1>
					<p>
						{history
							? "Search investigations saved in this workspace."
							: total
								? `${rows.filter((r) => r.severity === "critical" || r.severity === "high").length} high or critical incidents · ${duration(Math.round(rows.reduce((n, r) => n + r.duration, 0) / total))} average duration`
								: "Investigation outcomes across your local workspace."}
					</p>
				</div>
				<button
					type="button"
					onClick={() => {
						refresh();
						reloadPackages((current) => current + 1);
					}}
					className="refresh"
					aria-label="Refresh history"
				>
					<RefreshCw />
					Refresh
				</button>
			</div>
			{!history && (
				<div className="metrics">
					{metrics.map(([text, n, Icon, color]) => (
						<div className="panel metric" key={text}>
							<div className={`tile ${color}`}>
								<Icon />
							</div>
							<div>
								<span>{text}</span>
								<strong>{n}</strong>
							</div>
						</div>
					))}
				</div>
			)}
			{!history && (
				<div className="dashboard-queues">
				<section className="panel stack review-summary" aria-live="polite">
					<div className="between">
						<h2>Approval package status</h2>
						<strong>
							{packages
								? `${latestPackages.filter((item) => item.review_status === "pending_review").length} pending review`
								: "Checking status"}
						</strong>
					</div>
					{packageError ? (
						<p role="status">Approval package status is unavailable.</p>
					) : !packages ? (
						<p role="status">Loading review status…</p>
					) : latestPackages.length ? (
						<div className="review-summary-list">
							{latestPackages.slice(0, 5).map((item) => {
								const row = rows.find(
									(candidate) =>
										candidate.investigation_id === item.investigation_id,
								);
								return (
									<Link
										className="review-summary-item"
										to={path(item.investigation_id, "remediation")}
										key={item.package_id}
									>
										<span>
											<strong>
												{row ? investigationTitle(row) : "Investigation review"}
											</strong>
											<small>
												Version {item.version} · {stamp(item.created_at)}
											</small>
										</span>
										<span className={`badge ${item.review_status}`}>
											{label(item.review_status)}
										</span>
									</Link>
								);
							})}
						</div>
					) : (
						<p>No approval packages have been prepared.</p>
					)}
				</section>
				<section className="panel stack priority-summary">
					<div className="between">
						<h2>Priority incidents</h2>
						<strong>{priorityCount} high or critical</strong>
					</div>
					{priorityRows.length ? (
						<div className="priority-list">
							{priorityRows.map((row) => (
								<Link className="priority-item" to={path(row.investigation_id)} key={row.investigation_id}>
									<span className={`priority-mark ${row.severity}`} aria-hidden="true" />
									<span className="priority-copy">
										<strong>{investigationTitle(row)}</strong>
										<small>{resourceName(row.resource)} · {row.domains.map(label).join(", ") || "Domain unclassified"}</small>
									</span>
									<Badge value={row.outcome} />
									<ChevronRight aria-hidden="true" />
								</Link>
							))}
						</div>
					) : (
						<p>No high or critical investigations are recorded.</p>
					)}
					{priorityCount > priorityRows.length && (
						<Link className="priority-more" to="/history">View all priority investigations <ArrowRight aria-hidden="true" /></Link>
					)}
				</section>
				</div>
			)}
			{!total ? (
				<>
					<div className="panel welcome">
						<Blueprint />
						<div>
							<div className="eyebrow">
								<ScanSearch /> INVESTIGATION CONSOLE
							</div>
							<h2>Investigate your first signal</h2>
							<p>
								Trace an alert back to its source. Start with a synthetic
								scenario or submit a signal from the local catalog.
							</p>
							<Link className="primary" to="/new">
								Run first investigation <ArrowRight />
							</Link>
						</div>
					</div>
					<h2>Demo scenarios</h2>
					<div className="quick">
						{scenarios.map(([id, title, , , Icon, color]) => (
							<Link className="panel shortcut" to={`/new?case=${id}`} key={id}>
								<span className={`tile ${color}`}>
									<Icon />
								</span>
								<strong>{title}</strong>
								<ArrowUpRight />
							</Link>
						))}
					</div>
				</>
			) : (
				<>
					{history && (
						<div className="filters" onChangeCapture={() => p(0)}>
							<label className="search">
								<Search />
								<input
									type="search"
									aria-label="Search history"
									placeholder="Search resource, domain or ID"
									value={query}
									onChange={(e) => q(e.target.value)}
								/>
							</label>
							<Options
								name="outcomes"
								values={rows.map((r) => r.outcome)}
								value={outcome}
								set={o}
							/>
							<Options
								name="severities"
								values={rows.map((r) => r.severity)}
								value={severity}
								set={s}
							/>
							<Options
								name="domains"
								values={rows.flatMap((r) => r.domains)}
								value={domain}
								set={d}
							/>
							<select
								aria-label="Date ordering"
								value={order}
								onChange={(e) => sort(e.target.value)}
							>
								<option>Newest</option>
								<option>Oldest</option>
							</select>
						</div>
					)}
					<section className="panel flush">
						<div className="between inset">
							<h2>
								{history
									? `${filtered.length} results`
									: "Recent investigations"}
							</h2>
							{!history && (
								<Link to="/history">
									View history <ArrowRight />
								</Link>
							)}
						</div>
						<div className="scroll">
							<table className="investigation-table">
								<thead>
									<tr>
										{[
											"Investigation",
											"Resource",
											"Outcome",
											"Severity",
											"Domain",
											"Duration",
											"Created · UTC",
											"",
										].map((k) => (
											<th key={k}>{k}</th>
										))}
									</tr>
								</thead>
								<tbody>
									{list.map((r) => (
										<tr key={r.investigation_id}>
											<td>
												<Link
													to={path(
														r.investigation_id,
														["timeline", "evidence", "dependencies"].includes(
															params.get("choose") || "",
														)
															? params.get("choose") || "overview"
															: "overview",
													)}
												>
													<strong>{investigationTitle(r)}</strong>
												</Link>
											</td>
											<td>
												<span className="mobile-cell-label">Resource</span>
												{resourceName(r.resource)}
											</td>
											<td>
												<span className="mobile-cell-label">Outcome</span>
												<Badge value={r.outcome} />
											</td>
											<td>
												<span className="mobile-cell-label">Severity</span>
												<span className={`tone ${r.severity}`}>
													{label(r.severity)}
												</span>
											</td>
											<td>
												<span className="mobile-cell-label">Domain</span>
												{r.domains.map(label).join(", ") || "—"}
											</td>
											<td>
												<span className="mobile-cell-label">Duration</span>
												{duration(r.duration)}
											</td>
											<td>
												<span className="mobile-cell-label">Created UTC</span>
												{stamp(r.created)}
											</td>
											<td>
												<ChevronRight />
											</td>
										</tr>
									))}
								</tbody>
							</table>
						</div>
						{!list.length && (
							<p className="inset">No matching investigations.</p>
						)}
						{history && filtered.length > 10 && (
							<div className="row inset">
								<button
									type="button"
									disabled={!page}
									onClick={() => p(page - 1)}
								>
									Previous
								</button>
								Page {page + 1} of {Math.ceil(filtered.length / 10)}
								<button
									type="button"
									disabled={(page + 1) * 10 >= filtered.length}
									onClick={() => p(page + 1)}
								>
									Next
								</button>
							</div>
						)}
					</section>
					{!history && (
						<div className="distributions">
							<section className="panel">
								<h2>Outcomes</h2>
								<div className="ringrow">
									<div
										className="ring"
										style={{
											background:
												"conic-gradient(#fb777d 0 " +
												(counts[0] / total) * 100 +
												"%,#39d5ad 0 " +
												((counts[0] + counts[1]) / total) * 100 +
												"%,#f8be62 0)",
										}}
									>
										<b>{total}</b>
									</div>
									<div className="stack">
										{metrics.slice(1).map(([name, n, , c]) => (
											<div className={`row ${c}`} key={name}>
												<i />
												{name} · {n}
											</div>
										))}
									</div>
								</div>
							</section>
							<section className="panel">
								<h2>Severity</h2>
								{bars(rows.map((r) => r.severity))}
							</section>
							<section className="panel">
								<h2>Failure domains</h2>
								{bars(
									rows.flatMap((r) =>
										r.domains.length ? r.domains : ["unclassified"],
									),
								)}
							</section>
						</div>
					)}
				</>
			)}
		</>
	);
}

type Props = {
	runtime: Runtime;
	mode: Mode;
	setMode: (m: Mode) => void;
	refresh: () => void;
};
type SelectedEvidence = EvidenceUpload & { localKey: string; fields: string[] };
const uploadCategories: [UploadCategory, string][] = [
	["application_logs", "Application logs"],
	["infrastructure_logs", "Infrastructure logs"],
	["metrics", "Metrics"],
	["pipeline_history", "Pipeline execution history"],
	["schema_snapshots", "Schema snapshots"],
	["database_errors", "Database errors"],
	["configuration_history", "Configuration history"],
	["deployment_history", "Deployment history"],
	["permission_observations", "Permission observations"],
	["dependency_relationships", "Dependency relationships"],
	["api_responses", "API responses"],
	["data_quality", "Data quality"],
	["cloud_services", "Cloud service observations"],
	["historical_incidents", "Historical incidents"],
];
const categoryLabel = (value?: UploadCategory | null) =>
	uploadCategories.find(([category]) => category === value)?.[1] || "Select category";

function fileFields(filename: string, content: string) {
	try {
		const suffix = filename.toLowerCase().split(".").pop();
		if (suffix === "csv") {
			const header = content.split(/\r?\n/, 1)[0] || "";
			const fields: string[] = [];
			let field = "";
			let quoted = false;
			for (let index = 0; index < header.length; index++) {
				const character = header[index];
				if (character === '"') {
					if (quoted && header[index + 1] === '"') {
						field += '"';
						index++;
					} else quoted = !quoted;
				} else if (character === "," && !quoted) {
					fields.push(field.trim());
					field = "";
				} else field += character;
			}
			fields.push(field.trim());
			return fields.filter(Boolean);
		}
		const candidate = suffix === "json"
			? content
			: content.split(/\r?\n/).find((entry) => entry.trim());
		if (!candidate) return [];
		const parsed: unknown = JSON.parse(candidate);
		const row = Array.isArray(parsed) ? parsed.find((value) => value && typeof value === "object") : parsed;
		return row && typeof row === "object" && !Array.isArray(row) ? Object.keys(row) : [];
	} catch {
		return [];
	}
}

function suggestedCategory(
	filename: string,
	content: string,
): UploadCategory | null {
	const extension = filename.toLowerCase().split(".").pop();
	if (extension === "log" || extension === "txt") return "application_logs";
	const keys = new Set(fileFields(filename, content).map((field) => field.toLowerCase()));
	const signatures: [string[], UploadCategory][] = [
		[["dataset", "table", "columns"], "schema_snapshots"],
		[["pipeline", "run", "status"], "pipeline_history"],
		[["metric", "value"], "metrics"],
		[["target", "relationship"], "dependency_relationships"],
		[["environment", "settings"], "configuration_history"],
		[["commit", "files"], "deployment_history"],
		[["check", "observed"], "data_quality"],
		[["incident", "affected"], "historical_incidents"],
		[["service", "kind", "status"], "cloud_services"],
		[["message"], "application_logs"],
	];
	const matches = signatures.filter(([required]) => required.every((key) => keys.has(key)));
	return matches.length === 1 ? matches[0][1] : null;
}

function signalFrom(form: HTMLFormElement): Signal {
	const fields = new FormData(form);
	const val = (key: string) => String(fields.get(key) || "").trim();
	if (!val("message") || !val("source") || !val("timestamp") || !val("resource_id"))
		throw Error("Enter a source, resource, alert message and UTC time.");
	if (
		!/^[\w.-]+$/.test(val("source")) ||
		/https?:\/\/|[\\/]|[;$|^\x60<>]|\b(select|delete|insert|update|drop|alter|exec|powershell|cmd|bash|curl|sudo|bearer|password|secret|token|api.key|chmod|wget|rm|sh|invoke-expression)\b/i.test(
			val("message"),
		)
	)
		throw Error("Use plain alert text without commands, paths, URLs or credentials.");
	const timestamp = new Date(`${val("timestamp")}Z`);
	if (Number.isNaN(timestamp.valueOf())) throw Error("Enter a valid UTC time.");
	return {
		source: val("source"),
		resource_id: val("resource_id"),
		timestamp: timestamp.toISOString(),
		message: val("message"),
		...(val("severity_hint") ? { severity_hint: val("severity_hint") } : {}),
		...(val("correlation_id") ? { correlation_id: val("correlation_id") } : {}),
	};
}

export function Start({ runtime, mode, setMode, refresh }: Props) {
	const nav = useNavigate(),
		[params, change] = useSearchParams(),
		form = useRef<HTMLFormElement>(null),
		processed = useRef(new Set<string>()),
		polling = useRef(false);
	const view = params.get("view") || (params.get("signal") === "custom" ? "custom" : "demo");
	const [busy, setBusy] = useState(false),
		[error, fail] = useState(""),
		[seconds, elapsed] = useState(0),
		[evidence, setEvidence] = useState<SelectedEvidence[]>([]),
		[preview, setPreview] = useState<Awaited<ReturnType<typeof api.previewUpload>>>(),
		[validating, setValidating] = useState(false),
		[monitoring, setMonitoring] = useState(false),
		[liveState, setLiveState] = useState("not_configured"),
		[liveResource, setLiveResource] = useState<string | null>(null);
	useEffect(() => {
		if (!busy) return;
		const start = Date.now();
		const interval = setInterval(() => elapsed(Math.floor((Date.now() - start) / 1000)), 500);
		return () => clearInterval(interval);
	}, [busy]);
	useEffect(() => {
		if (view !== "live") return;
		let active = true;
		api.liveStatus().then((result) => {
			if (active) {
				setLiveState(result.status);
				setLiveResource(result.resource);
			}
		}).catch(() => active && setLiveState("source_unavailable"));
		return () => { active = false; };
	}, [view]);
	async function run(scenario?: string, signal?: Signal, files?: EvidenceUpload[], live = false) {
		if (busy) return;
		setBusy(true);
		elapsed(0);
		fail("");
		try {
			const result = live && signal
				? await api.startLive(mode, signal)
				: files && signal
					? (await api.startUpload(mode, signal, files)).report
					: await api.start(mode, scenario, signal);
			refresh();
			nav(path(result.investigation_id));
		} catch (cause) {
			fail((cause as Error).message);
			setBusy(false);
		}
	}
	async function addFiles(incoming: FileList | File[]) {
		const next = [...evidence];
		for (const file of Array.from(incoming)) {
			if (next.length >= 10) { fail("Choose no more than 10 evidence files."); break; }
			if (file.size > 512 * 1024) { fail(`${file.name}: file exceeds 512 KiB.`); continue; }
			if (next.reduce((total, item) => total + new TextEncoder().encode(item.content).length, 0) + file.size > 2 * 1024 * 1024) {
				fail("Combined evidence files must be 2 MiB or smaller.");
				break;
			}
			if (!/\.(json|jsonl|ndjson|csv|log|txt)$/i.test(file.name)) {
				fail(`${file.name}: choose JSON, JSONL, CSV or a text log file.`);
				continue;
			}
			const content = await file.text();
					next.push({
					localKey: `${file.name}-${file.size}-${file.lastModified}-${next.length}`,
				filename: file.name,
				content,
				category: suggestedCategory(file.name, content),
				field_mapping: {},
				fields: fileFields(file.name, content),
			});
		}
		setEvidence(next);
		setPreview(undefined);
	}
	function updateEvidence(index: number, update: Partial<SelectedEvidence>) {
		setEvidence((current) => current.map((item, itemIndex) => {
			if (itemIndex !== index) return item;
			if (update.field_mapping) {
				const field_mapping = { ...update.field_mapping };
				for (const [key, value] of Object.entries(field_mapping))
					if (!value) delete field_mapping[key];
				return { ...item, ...update, field_mapping };
			}
			return { ...item, ...update };
		}));
		setPreview(undefined);
	}
	async function validateEvidence() {
		try {
			if (!form.current) throw Error("Signal form is unavailable.");
			const signal = signalFrom(form.current);
			if (!evidence.length) throw Error("Add at least one evidence file.");
			setValidating(true);
			const result = await api.previewUpload(
				signal,
				evidence.map(({ localKey, fields, ...file }) => file),
			);
			setPreview(result);
		} catch (cause) {
			fail((cause as Error).message);
		} finally {
			setValidating(false);
		}
	}
	function downloadTemplate() {
		const content = `timestamp,resource,level,message,status,metric,value,unit\\n${new Date().toISOString()},service-a,error,Example failure,failed,request_error_rate,0.12,ratio\\n`;
		const url = URL.createObjectURL(new Blob([content], { type: "text/csv;charset=utf-8" }));
		const link = document.createElement("a");
		link.href = url;
		link.download = "nexus-evidence-template.csv";
		link.click();
		window.setTimeout(() => URL.revokeObjectURL(url), 0);
	}
	async function submit(e: FormEvent<HTMLFormElement>) {
		e.preventDefault();
		try {
			const signal = signalFrom(e.currentTarget);
			if (view === "live") {
				await run(undefined, signal, undefined, true);
				return;
			}
			if (evidence.length && !preview?.usable)
				throw Error("Validate the selected evidence files before starting.");
			const files = evidence.map(({ localKey, fields, ...file }) => file);
			await run(undefined, signal, files.length ? files : undefined);
		} catch (cause) {
			fail((cause as Error).message);
		}
	}
	const pollLive = useCallback(async () => {
		if (polling.current) return;
		polling.current = true;
		try {
			const snapshot = await api.liveObservations();
			setLiveState(snapshot.status);
			setLiveResource(snapshot.resource);
			for (const event of snapshot.observations) {
				const key = `${event.resource}|${event.timestamp}|${event.message}`;
				if (processed.current.has(key)) continue;
				const remember = () => {
					processed.current.add(key);
					if (processed.current.size > 500)
						processed.current.delete(processed.current.values().next().value as string);
				};
				if (!/\b(error|critical|fatal|failed|failure|exception|unavailable)\b/i.test(`${event.severity || ""} ${event.message}`)) {
					remember();
					continue;
				}
				setLiveState("investigating");
				try {
					const result = await api.startLive(mode, {
						source: event.source,
						resource_id: event.resource,
						timestamp: event.timestamp,
						message: event.message,
						severity_hint: /critical|fatal/i.test(event.severity || "") ? "critical" : "high",
						...(event.correlation_id ? { correlation_id: event.correlation_id } : {}),
					});
					remember();
					setLiveState("investigation_completed");
					refresh();
					nav(path(result.investigation_id));
				} catch {
					setLiveState("investigation_failed");
				}
				return;
			}
		} catch {
			setLiveState("source_unavailable");
		} finally {
			polling.current = false;
		}
	}, [mode, nav, refresh]);
	useEffect(() => {
		if (view !== "live" || !monitoring) return;
		void pollLive();
		const timer = window.setInterval(() => void pollLive(), 5_000);
		return () => window.clearInterval(timer);
	}, [view, monitoring, pollLive]);
	const visibleState = liveState === "not_configured" ? "Not configured"
		: liveState === "source_unavailable" ? "Source unavailable"
		: liveState === "investigation_failed" ? "Investigation failed"
		: liveState === "paused" ? "Paused"
		: liveState === "investigating" ? "Investigating"
		: liveState === "investigation_completed" ? "Investigation completed"
		: liveState === "no_recent_observations" ? "No recent observations"
		: monitoring ? "Monitoring" : "Connected";
	return (
		<>
			<div className="heading"><div><h1>New investigation</h1><p>Choose a predefined case, upload evidence or connect to the configured live log.</p></div></div>
			{busy ? <section className="panel running" role="status"><LoaderCircle className="spin" /><h2>Investigation running · {seconds}s</h2><p>Waiting for the backend to return the completed report. Leaving this page won’t cancel the request.</p></section> : <>
				<div className="between actions"><div className="segments" role="tablist" aria-label="Investigation source">
					<button type="button" role="tab" aria-selected={view === "demo"} onClick={() => change({ view: "demo" })}><Boxes />Demo scenarios</button>
					<button type="button" role="tab" aria-selected={view === "custom"} onClick={() => change({ view: "custom" })}><FileSearch />Custom investigation</button>
					<button type="button" role="tab" aria-selected={view === "live"} onClick={() => change({ view: "live" })}><Activity />Live investigation</button>
				</div><label className="row">Execution mode <select value={mode} onChange={(event) => setMode(event.target.value as Mode)}>{(Object.keys(modes) as Mode[]).map((key) => <option key={key} value={key} disabled={key === "ai_assisted" && !runtime.ai_configured}>{modes[key]}{key === "ai_assisted" && !runtime.ai_configured ? " · configuration required" : ""}</option>)}</select></label></div>
				<p className="hint"><ShieldCheck />{mode === "ai_assisted" ? "Configured provider may receive masked context and incur charges." : mode === "simulated_ai" ? "Local policy simulation. No external model calls." : "Local rules only. No model calls or external credentials."}</p>
				{error && <div className="warning" role="alert"><TriangleAlert />{error}</div>}
				{view === "demo" ? <div className="cards">{scenarios.filter(([id]) => runtime.demos.includes(id)).map(([id, title, desc, type, Icon, color]) => <section className={`panel scenario ${params.get("case") === id ? "chosen" : ""}`} key={id}><div className="between"><span className={`tile ${color}`}><Icon /></span><code>{type}</code></div><h2>{title}</h2><p>{desc}</p><small>Synthetic · coldchain</small><button type="button" onClick={() => void run(id)}>Start investigation<ArrowRight /></button></section>)}</div> : <form ref={form} noValidate className="panel stack" onSubmit={submit}>
					<h2>{view === "live" ? "Live signal" : "Incident signal"}</h2>
					<p>{view === "live" ? "Reads only the administrator-configured local log file. The file is never changed." : "Submit a signal and optional evidence files. Uploaded evidence is isolated from demo and live sources."}</p>
					{view === "live" && <section className="live-status panel"><div className="between"><b>Source status</b><span className={`badge ${liveState === "connected" ? "blue" : ""}`}>{visibleState}</span></div><p>{liveState === "not_configured" ? "Set INCIDENT_INTELLIGENCE_LIVE_LOG_PATH and INCIDENT_INTELLIGENCE_LIVE_LOG_RESOURCE, then restart NEXUS." : liveState === "source_unavailable" ? "The configured log source cannot be read. Check its local file and permission." : liveState === "investigation_failed" ? "The log source was read, but investigation failed. Monitoring will retry the event." : `Configured resource: ${liveResource ? resourceName(liveResource) : "Unavailable"}`}{liveState === "connected" ? " · Recent observations are available." : liveState === "no_recent_observations" ? " · No recent timestamped observations were found." : ""}</p><button type="button" disabled={liveState === "not_configured" || liveState === "source_unavailable"} onClick={() => { if (monitoring) { setMonitoring(false); setLiveState("paused"); } else { processed.current.clear(); setMonitoring(true); } }}>{monitoring ? "Pause monitoring" : "Start monitoring"}</button><small>Monitoring is opt-in. Repeated matching alerts are deduplicated for five minutes within this process.</small></section>}
					<div className="split"><label>Source<input name="source" defaultValue={view === "live" ? "configured-live-log" : "operator"} maxLength={128} required /></label><label>Resource<input name="resource_id" list="known-resources" value={view === "live" ? liveResource || "" : undefined} defaultValue={view === "live" ? undefined : runtime.resources[0] || ""} maxLength={64} required readOnly={view === "live"} /><datalist id="known-resources">{runtime.resources.map((resource) => <option key={resource} value={resource} />)}</datalist></label></div>
					<label>Alert message<textarea name="message" required maxLength={1000} placeholder="Describe the unexpected behavior you observed." /></label>
					<div className="split"><label>Signal time · UTC<input name="timestamp" type="datetime-local" defaultValue={new Date().toISOString().slice(0, 16)} required /></label><label>Severity hint (optional)<select name="severity_hint" defaultValue=""><option value="">No hint</option><option value="low">Low</option><option value="medium">Medium</option><option value="high">High</option><option value="critical">Critical</option></select></label></div>
					<label>Correlation ID (optional)<input name="correlation_id" maxLength={256} /></label>
					{view === "custom" && <section className="upload-area stack"><div className="between"><div><h3>Supporting evidence files</h3><p>JSON, JSONL, CSV and plain-text logs · 10 files maximum · 512 KiB each · 2 MiB total.</p></div><button type="button" onClick={downloadTemplate}>Download CSV template</button></div><label className="dropzone" onDragOver={(event) => event.preventDefault()} onDrop={(event) => { event.preventDefault(); void addFiles(event.dataTransfer.files); }}>Drop files here or select files<input aria-label="Select evidence files" type="file" multiple accept=".json,.jsonl,.ndjson,.csv,.log,.txt" onChange={(event) => { if (event.target.files) void addFiles(event.target.files); event.target.value = ""; }} /></label>
						{evidence.map((item, index) => <article className="panel upload-file" key={item.localKey}><div className="between"><div><b>{item.filename}</b><small>{item.fields.length ? `${item.fields.length} fields detected` : "Plain-text records"}</small></div><button type="button" aria-label={`Remove ${item.filename}`} onClick={() => { setEvidence((current) => current.filter((_, i) => i !== index)); setPreview(undefined); }}>Remove</button></div><label>Detected evidence category<select value={item.category || ""} onChange={(event) => updateEvidence(index, { category: event.target.value as UploadCategory || null })}><option value="">Choose a category</option>{uploadCategories.map(([category, title]) => <option value={category} key={category}>{title}</option>)}</select></label><div className="split">{(["resource", "timestamp", "message", "status"] as const).map((key) => <label key={key}>{key === "resource" ? "Resource field" : key === "timestamp" ? "Timestamp field" : key === "message" ? "Message field" : "Status field"}<select value={item.field_mapping[key] || ""} onChange={(event) => updateEvidence(index, { field_mapping: { ...item.field_mapping, [key]: event.target.value } })}><option value="">Automatic / not mapped</option>{key === "resource" && <option value="__signal_resource__">Use the signal resource</option>}{item.fields.map((field) => <option key={field} value={field}>{field}</option>)}</select></label>)}</div></article>)}
						{evidence.length > 0 && <div className="row"><button type="button" disabled={validating} onClick={() => void validateEvidence()}>{validating ? "Validating files…" : "Validate evidence"}</button>{preview && <span>{preview.accepted_records} accepted · {preview.rejected_records} rejected</span>}</div>}
						{preview?.files.map((item) => <div className="upload-validation" key={item.filename}><b>{item.filename} · {categoryLabel(item.category)}</b><small>{item.accepted_records} accepted · {item.rejected_records} rejected</small>{item.messages.map((message) => <small key={message}>{message}</small>)}</div>)}</section>}
					<button className="primary" type="submit" disabled={view === "live" && (liveState === "not_configured" || liveState === "source_unavailable")}>{view === "live" ? "Investigate current live evidence" : evidence.length ? "Start uploaded investigation" : "Start investigation"}<ArrowRight /></button>
				</form>}
			</>}
		</>
	);
}
