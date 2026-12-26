import { createRoot } from "react-dom/client";
import { useState, useCallback, useEffect } from "react";
import {
	HashRouter,
	Link,
	NavLink,
	Route,
	Routes,
	useLocation,
	useParams,
} from "react-router";
import {
	Activity,
	BookOpen,
	Box,
	ChevronRight,
	Clock3,
	Database,
	GitBranch,
	History,
	LayoutGrid,
	Menu,
	PanelLeftClose,
	Plus,
	Radio,
	ShieldCheck,
	SquarePlus,
	X,
} from "lucide-react";
import "@fontsource-variable/inter/index.css";
import {
	api,
	brand,
	modes,
	path,
	useLoad,
	label,
	resourceName,
	type Mode,
} from "./api";
import { Overview, Start } from "./pages";
import { Workspace } from "./workspace";
import "./style.css";

function Logo() {
	return (
		<svg width="36" height="36" viewBox="0 0 40 40" aria-hidden="true">
			<path fill="#39dafc" d="M2 34V12l7-6v19l15-15h9L9 34Z" />
			<path fill="#568aff" d="M38 6v22l-7 6V15L16 30H7L31 6Z" />
			<path fill="#c1f6ff" d="m9 6 11 11-5 5-6-6zM31 34 20 23l5-5 6 6z" />
		</svg>
	);
}
function App() {
	const { pathname } = useLocation();
	const [collapsed, collapse] = useState(false),
		[drawer, show] = useState(false);
	const [mode, setMode] = useState<Mode>("offline_deterministic");
	const [tick, refresh] = useState(0);
	const runtime = useLoad(api.runtime, String(tick)),
		health = useLoad(api.health, String(tick));
	const hist = useLoad(api.history, String(tick));
	const active =
		pathname.split("/")[1] === "report" ? pathname.split("/")[2] : undefined;
	const selected = active || hist.value?.[0]?.investigation_id;
	const section = pathname.split("/")[3];
	const groups = [
		[
			"Workspace",
			[
				["/", "Dashboard", LayoutGrid],
				["/new", "New investigation", SquarePlus],
				["/history", "History", History],
			],
		],
		[
			"Analysis",
			[
				["evidence", "Evidence explorer", Database],
				["timeline", "Timeline", Clock3],
				["dependencies", "Dependency graph", GitBranch],
			],
		],
		[
			"System",
			[
				["/runtime", "Runtime status", Activity],
				["/about", "Documentation", BookOpen],
			],
		],
	] as const;
	const title = active
		? "Investigation"
		: groups
				.flatMap(([, items]) => [...items])
				.find(([href]) => href === pathname)?.[1] || "Workspace";
	useEffect(() => {
		document.title = `${(pathname.startsWith("/report/") ? `${section} \u00b7 ` : "") + title} · ${brand.name}`;
		show(false);
		window.scrollTo(0, 0);
	}, [title, pathname, section]);
	useEffect(() => {
		const close = (e: KeyboardEvent) => {
			if (e.key === "Escape") show(false);
		};
		window.addEventListener("keydown", close);
		return () => window.removeEventListener("keydown", close);
	}, []);
	const online = !!health.value && !hist.error && !runtime.error;
	const retry = () => refresh((i) => i + 1);
	const error = health.error || hist.error || runtime.error;
	return (
		<div className={`shell ${collapsed ? "mini " : ""}${drawer ? "open" : ""}`}>
			<button
				type="button"
				className="skip"
				onClick={(e) => {
					e.preventDefault();
					document.getElementById("content")?.focus();
				}}
			>
				Skip navigation
			</button>
			{drawer && (
				<button
					type="button"
					aria-label="Close navigation"
					className="shade"
					onClick={() => show(false)}
				/>
			)}
			<aside>
				<div className="brand">
					<Logo />
					<div>
						<strong>{brand.name}</strong>
						<small>{brand.subtitle}</small>
					</div>
					<button
						type="button"
						className="icon mobile"
						aria-label="Dismiss menu"
						onClick={() => show(false)}
					>
						<X />
					</button>
				</div>
				<nav>
					{groups.map(([group, items]) => (
						<div key={group}>
							<h3>{group}</h3>
							{items.map(([href, name, Icon]) => {
								const analysis = !href.startsWith("/");
								const to = analysis
									? selected
										? path(selected, href)
										: `/history?choose=${href}`
									: href;
								return (
									<NavLink
										end
										to={to}
										title={name}
										key={name}
										onClick={() => show(false)}
										className={({ isActive }) =>
											`${
												(analysis ? section === href : isActive)
													? "active "
													: ""
											}nav`
										}
									>
										<Icon />
										<span>{name}</span>
									</NavLink>
								);
							})}
						</div>
					))}
				</nav>
				<div className="foot">
					<div className="row">
						<ShieldCheck />
						<span>Read-only access</span>
					</div>
					<small>Level 1 · Local workspace</small>
				</div>
			</aside>
			<div className="body">
				<header>
					<div className="row">
						<button
							type="button"
							className="icon desktop"
							aria-label="Toggle sidebar"
							onClick={() => collapse(!collapsed)}
						>
							<PanelLeftClose />
						</button>
						<button
							type="button"
							className="icon mobile"
							aria-label="Open navigation"
							onClick={() => show(true)}
						>
							<Menu />
						</button>
						<span className="crumb">{title}</span>
						{active && <ChevronRight />}
					</div>
					<div className="row">
						<Link to="/runtime" className="connection">
							<i className={online ? "good" : error ? "bad" : ""} />
							{online ? "Connected" : error ? "Offline" : "Checking"}
						</Link>
						<span className="mode">
							<Box />
							{
								modes[
									hist.value?.find((r) => r.investigation_id === active)
										?.mode || mode
								]
							}
						</span>
						{pathname !== "/new" && (
							<Link
								className="primary"
								to="/new"
								aria-label="New investigation"
							>
								<Plus />
								<span>New investigation</span>
							</Link>
						)}
					</div>
				</header>
				<main id="content" tabIndex={-1}>
					{error && (
						<div role="alert" className="warning">
							{error}
							<button type="button" onClick={retry}>
								Retry
							</button>
						</div>
					)}
					<Routes>
						{["/", "/history"].map((url) => (
							<Route
								key={url}
								path={url}
								element={
									hist.value ? (
										<Overview
											rows={hist.value}
											history={url !== "/"}
											refresh={retry}
										/>
									) : (
										!error && <p>Loading investigations…</p>
									)
								}
							/>
						))}
						<Route
							path="/new"
							element={
								runtime.value ? (
									<Start
										runtime={runtime.value}
										mode={mode}
										setMode={setMode}
										refresh={retry}
									/>
								) : (
									!error && <p>Checking environments…</p>
								)
							}
						/>
						<Route
							path="/report/:id/:tab"
							element={<LoadReport rows={hist.value || []} />}
						/>
						<Route
							path="/runtime"
							element={
								<>
									<div className="heading">
										<h1>Runtime status</h1>
										<button type="button" onClick={retry}>
											Check again
										</button>
									</div>
									<div className="panel stack">
										<h2>
											<Radio /> Local backend
										</h2>
										<p>
											{online
												? `Backend is available. Version ${health.value?.version}.`
												: "Backend availability has not been confirmed."}
										</p>
										<p>Selected execution mode: {modes[mode]}</p>
										<p>
											AI provider:{" "}
											{runtime.value?.ai_configured
								? runtime.value.provider === "openai_compatible" &&
								  runtime.value.model_identifier?.startsWith("gemini-")
									? `Google Gemini ${runtime.value.model_identifier} is configured through the OpenAI-compatible adapter.`
									: `${label(runtime.value.provider)}${runtime.value.model_identifier ? ` (${runtime.value.model_identifier})` : ""} is configured.`
												: "No AI provider is configured."}
										</p>
										<p>
											Model availability:{" "}
											{runtime.value?.model_available
								? runtime.value.connection_status === "response_received"
									? "Available (response received)"
									: "Available"
												: "Not verified"}
										</p>
										<p>
											Provider connection:{" "}
											{runtime.value
												? label(runtime.value.connection_status)
												: "Not checked"}
										</p>
										<p>
											Model requests: {runtime.value?.model_calls ?? 0}; tokens:{" "}
											{runtime.value?.reported_tokens ?? 0} reported,{" "}
											{runtime.value?.estimated_tokens ?? 0} estimated.
										</p>
										<p>
											Authorized resources:{" "}
											{runtime.value?.resources.map(resourceName).join(", ") ||
												"Unavailable"}
										</p>
										<p>Investigation access is read-only.</p>
										<a href="/openapi.json">View OpenAPI schema ↗</a>
									</div>
								</>
							}
						/>
						<Route
							path="/about"
							element={
								<>
									<h1>Documentation</h1>
									<div className="panel stack">
										<h2>
											{brand.name} · {brand.subtitle}
										</h2>
										<p>
											Start a demonstration or submit a signal for an authorized
											catalog resource. Offline mode uses local rules.
											Simulation uses a local policy. Only configured
											AI-assisted runs can send context to a model.
										</p>
										<h2>Reading a report</h2>
										<p>
											Review the incident outcome and root cause separately. An
											immediate failure can be confirmed even when its
											underlying cause remains unknown. Select an evidence
											citation to inspect the sanitized observation and
											collection details.
										</p>
										<p>
											Confidence describes the strength of available evidence.
											Dependency links show recorded topology; they do not prove
											impact or causation. Recorded replay shows events saved
											after the investigation completes.
										</p>
										<Link to="/new">Start an investigation →</Link>
										<a href="/openapi.json">OpenAPI schema ↗</a>
									</div>
								</>
							}
						/>
						<Route
							path="*"
							element={<Link to="/">Page unavailable · Go to dashboard</Link>}
						/>
					</Routes>
				</main>
			</div>
		</div>
	);
}
function LoadReport({ rows }: { rows: import("./api").Summary[] }) {
	const { id = "", tab = "" } = useParams();
	const loader = useCallback(() => api.workspace(id), [id]);
	const { value, error } = useLoad(loader, id);
	return error ? (
		<div role="alert" className="panel stack">
			{error}
			<Link to="/history">Open history</Link>
		</div>
	) : value ? (
		<Workspace key={id} {...value} rows={rows} tab={tab} />
	) : (
		<p role="status">Retrieving investigation…</p>
	);
}
const root = document.getElementById("root");
if (root)
	createRoot(root).render(
		<HashRouter>
			<App />
		</HashRouter>,
	);
