import { useState, useEffect, type FormEvent } from "react";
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
	Terminal,
	TriangleAlert,
} from "lucide-react";
import {
	api,
	short,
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
	const list = history
		? filtered.slice(page * 10, page * 10 + 10)
		: rows.slice(0, 6);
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
					onClick={refresh}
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
							<table>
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
													<small>{short(r.investigation_id)}</small>
												</Link>
											</td>
											<td>{resourceName(r.resource)}</td>
											<td>
												<Badge value={r.outcome} />
											</td>
											<td>
												<span className={`tone ${r.severity}`}>
													{label(r.severity)}
												</span>
											</td>
											<td>{r.domains.map(label).join(", ") || "—"}</td>
											<td>{duration(r.duration)}</td>
											<td>{stamp(r.created)}</td>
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
export function Start({ runtime, mode, setMode, refresh }: Props) {
	const nav = useNavigate(),
		[params, change] = useSearchParams();
	const custom = params.get("signal") === "custom";
	const [busy, set] = useState(false),
		[error, fail] = useState(""),
		[seconds, elapsed] = useState(0);
	useEffect(() => {
		if (!busy) return;
		const start = Date.now();
		const interval = setInterval(
			() => elapsed(Math.floor((Date.now() - start) / 1000)),
			500,
		);
		return () => clearInterval(interval);
	}, [busy]);
	async function run(scenario?: string, signal?: Signal) {
		if (busy) return;
		set(true);
		elapsed(0);
		fail("");
		try {
			const r = await api.start(mode, scenario, signal);
			refresh();
			nav(path(r.investigation_id));
		} catch (e) {
			fail((e as Error).message);
			set(false);
		}
	}
	function submit(e: FormEvent<HTMLFormElement>) {
		e.preventDefault();
		const fields = new FormData(e.currentTarget);
		const val = (k: string) => String(fields.get(k) || "").trim();
		if (
			!val("message") ||
			!val("source") ||
			!val("timestamp") ||
			!val("resource_id")
		)
			return fail(
				"Enter a source, authorized resource, alert message and UTC time.",
			);
		if (
			!/^[\w.-]+$/.test(val("source")) ||
			/https?:\/\/|[\\/]|[;$|^\x60<>]|\b(select|delete|insert|update|drop|alter|exec|powershell|cmd|bash|curl|sudo|bearer|password|secret|token|api.key|chmod|wget|rm|sh|invoke-expression)\b/i.test(
				val("message"),
			)
		)
			return fail(
				"Use a short source name and plain alert text without commands, paths, URLs or credentials.",
			);
		const date = new Date(`${val("timestamp")}Z`);
		if (Number.isNaN(date.valueOf())) return fail("Enter a valid UTC time.");
		run(undefined, {
			source: val("source"),
			resource_id: val("resource_id"),
			message: val("message"),
			timestamp: date.toISOString(),
		});
	}
	return (
		<>
			<div className="heading">
				<div>
					<h1>New investigation</h1>
					<p>Choose a synthetic environment or submit one abnormal signal.</p>
				</div>
			</div>
			{busy ? (
				<section className="panel running" role="status">
					<LoaderCircle className="spin" />
					<h2>Investigation running · {seconds}s</h2>
					<p>
						Waiting for the backend to return the completed report. Leaving this
						page won’t cancel the request.
					</p>
				</section>
			) : (
				<>
					<div className="between actions">
						<div className="segments">
							<button
								type="button"
								aria-pressed={!custom}
								onClick={() => change({})}
							>
								<Boxes />
								Demo scenarios
							</button>
							<button
								type="button"
								aria-pressed={custom}
								onClick={() => change({ signal: "custom" })}
							>
								<Terminal />
								Custom signal
							</button>
						</div>
						<label className="row">
							Execution mode
							<select
								value={mode}
								onChange={(e) => setMode(e.target.value as Mode)}
							>
								{(Object.keys(modes) as Mode[]).map((k) => (
									<option
										key={k}
										value={k}
										disabled={k === "ai_assisted" && !runtime.ai_configured}
									>
										{modes[k]}
										{k === "ai_assisted" && !runtime.ai_configured
											? " · configuration required"
											: ""}
									</option>
								))}
							</select>
						</label>
					</div>
					<p className="hint">
						<ShieldCheck />
						{mode === "ai_assisted"
							? "Configured provider may receive masked context and incur charges."
							: mode === "simulated_ai"
								? "Local policy simulation. No external model calls."
								: "Local rules only. No model calls or external credentials."}
					</p>
					{error && (
						<div className="warning" role="alert">
							<TriangleAlert />
							{error}
						</div>
					)}
					{custom ? (
						<form noValidate className="panel stack" onSubmit={submit}>
							<h2>Abnormal signal</h2>
							<p>
								Only authorized catalog resources are available. Text cannot
								grant access to external systems. Use the sample timestamp for
								local exports.
							</p>
							<div className="split">
								<label>
									Source
									<input
										name="source"
										defaultValue="local-monitor"
										maxLength={128}
										required
									/>
								</label>
								<label>
									Resource
									<select name="resource_id" defaultValue="transform" required>
										{runtime.resources.map((r) => (
											<option key={r} value={r}>
												{resourceName(r)}
											</option>
										))}
									</select>
								</label>
							</div>
							<label>
								Alert message
								<textarea
									required
									name="message"
									maxLength={1000}
									placeholder="Describe the unexpected behavior you observed."
								/>
							</label>
							<label>
								Signal time · UTC
								<input
									name="timestamp"
									type="datetime-local"
									defaultValue="2026-05-04T08:03"
									required
								/>
							</label>
							<button
								className="primary"
								disabled={!runtime.catalog_available}
								type="submit"
							>
								{runtime.catalog_available
									? "Start investigation"
									: "Source catalog unavailable"}
								<ArrowRight />
							</button>
						</form>
					) : (
						<div className="cards">
							{scenarios
								.filter(([id]) => runtime.demos.includes(id))
								.map(([id, title, desc, type, Icon, color]) => (
									<section
										className={
											"panel scenario " +
											(params.get("case") === id ? "chosen" : "")
										}
										key={id}
									>
										<div className="between">
											<span className={`tile ${color}`}>
												<Icon />
											</span>
											<code>{type}</code>
										</div>
										<h2>{title}</h2>
										<p>{desc}</p>
										<small>Synthetic · coldchain</small>
										<button type="button" onClick={() => run(id)}>
											Start investigation
											<ArrowRight />
										</button>
									</section>
								))}
						</div>
					)}
				</>
			)}
		</>
	);
}
