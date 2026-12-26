import { useEffect, useState } from "react";
import { Link } from "react-router";
import {
	AlertTriangle,
	Check,
	Download,
	FileText,
	RefreshCw,
	ShieldCheck,
} from "lucide-react";
import { stamp } from "./api";

export type Level2Plan = {
	investigation_id: string;
	eligibility: string;
	reason: string;
	eligibility_evidence: string[];
	missing_information: string[];
	additional_checks: string[];
	recommendation: null | {
		title: string;
		objective: string;
		target_resource: string;
		affected_component: string;
		verified_problem: string;
		proposed_change: string;
		technical_justification: string;
		evidence_ids: string[];
		preconditions: string[];
		assumptions: string[];
		expected_outcome: string;
		confidence: string;
		uncertainty: string[];
		preview: {
			current_state: string;
			proposed_state: string;
			reason: string;
			conceptual_only: boolean;
			evidence_ids: string[];
		};
		alternatives: {
			title: string;
			approach: string;
			target_resource: string;
			advantages: string[];
			disadvantages: string[];
			risks: string[];
			expected_impact: string[];
			reversibility: string;
			preconditions: string[];
			evidence_ids: string[];
		}[];
		preferred_rationale: string;
	};
	risk_level: string;
	risks: {
		category: string;
		description: string;
		applicability: string;
		consequence: string;
		severity: string;
		mitigation: string;
		evidence_ids: string[];
		assumption: string | null;
	}[];
	impact: {
		current_confirmed: string[];
		expected_benefit: string[];
		potential_negative: string[];
		directly_affected: string[];
		potential_downstream: string[];
		requiring_validation: string[];
		unknowns: string[];
	};
	validation: null | {
		before_change: string[];
		after_change: string[];
		success_criteria: string[];
		failure_criteria: string[];
	};
	rollback: null | {
		reversibility: string;
		prior_state: string;
		prerequisites: string[];
		triggers: string[];
		restoration: string[];
		verification: string[];
		residual_risk: string;
		limitations: string[];
	};
	safety_checks: { name: string; passed: boolean; detail: string }[];
	approval_eligible: boolean;
	approval_ready: boolean;
	eligibility_reasons: string[];
};
export type ApprovalPackage = {
	package_id: string;
	investigation_id: string;
	version: number;
	created_at: string;
	causal_chain: string[];
	causal_claim_ids?: string[];
	causal_claim_evidence?: Record<string, string[]>;
	evidence_labels?: Record<string, string>;
	executive_summary?: string;
	original_signal: {
		resource_id: string;
		message: string;
		timestamp: string;
	};
	investigation_outcome: string;
	severity: string;
	failure_domains: string[];
	root_cause: string | null;
	diagnosis_confidence: string;
	supporting_evidence: string[];
	contradictory_evidence: string[];
	missing_information: string[];
	affected_resources: string[];
	plan: Level2Plan;
	review_status: string;
	decision_history: {
		decision_id: string;
		package_version: number;
		action: string;
		reviewer: string | null;
		comments: string | null;
		decided_at: string;
		previous_status: string;
		current_status: string;
	}[];
	read_only_statement: string;
	investigation_usage: Record<string, unknown>;
	material_changes: string[];
};
type ReviewResult = { package: ApprovalPackage; message: string };

const apiBase = "";
const humanizeTimes = (value: string) =>
	value.replace(/\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:?\d{2})/g, (raw) => {
		const date = new Date(raw);
		return Number.isNaN(date.valueOf())
			? raw
			: new Intl.DateTimeFormat(undefined, { year: "numeric", month: "short", day: "numeric", hour: "numeric", minute: "2-digit", timeZoneName: "short" }).format(date);
	});
const uniqueText = (items: string[]) => [...new Set(items.map(humanizeTimes))];
async function request<T>(path: string, init?: RequestInit): Promise<T> {
	const response = await fetch(`${apiBase}${path}`, {
		...init,
		headers: { "Content-Type": "application/json", ...init?.headers },
	});
	if (!response.ok) {
		const body = (await response.json().catch(() => null)) as {
			detail?: string;
		} | null;
		throw new Error(body?.detail || "The Level 2 request could not be completed.");
	}
	return (await response.json()) as T;
}
const bullets = (items: string[], empty = "No additional information recorded.") =>
	items.length ? (
		<ul>
			{items.map((item, index) => (
				<li key={`${index}-${item}`}>{humanizeTimes(item)}</li>
			))}
		</ul>
	) : (
		<p>{empty}</p>
	);
const readable = (value: string) =>
	value.replaceAll("_", " ").replace(/^./, (first) => first.toUpperCase());

export function Level2Overview({
	investigationId,
	rootCauseVerified,
	falseAlarm,
}: {
	investigationId: string;
	rootCauseVerified: boolean;
	falseAlarm: boolean;
}) {
	const [plan, setPlan] = useState<Level2Plan | null>(null);
	const [pkg, setPackage] = useState<ApprovalPackage | null>(null);
	const [error, setError] = useState("");
	useEffect(() => {
		let active = true;
		Promise.all([
			request<Level2Plan>(`/investigations/${investigationId}/remediation`),
			request<ApprovalPackage[]>(
				`/approval-packages?investigation_id=${investigationId}`,
			),
		])
			.then(([nextPlan, packages]) => {
				if (!active) return;
				setPlan(nextPlan);
				setPackage(packages[0] || null);
			})
			.catch((reason: unknown) => {
				if (active)
					setError(reason instanceof Error ? reason.message : "Level 2 status is unavailable.");
			});
		return () => {
			active = false;
		};
	}, [investigationId]);
	return (
		<section className="panel stack">
			<div className="between">
				<h2>Remediation readiness</h2>
				<Link to={`/report/${investigationId}/remediation`}>Open review workspace</Link>
			</div>
			{error ? (
				<p role="status">{error}</p>
			) : !plan ? (
				<p role="status">Checking remediation eligibility…</p>
			) : (
				<div className="grid two">
					<p><strong>Diagnosis:</strong> {falseAlarm ? "No incident established" : rootCauseVerified ? "Originating cause verified" : "Root cause unresolved"}</p>
					<p><strong>Remediation:</strong> {readable(plan.eligibility)}</p>
					<p><strong>Change risk:</strong> {readable(plan.risk_level)}</p>
					<p><strong>Review:</strong> {pkg ? readable(pkg.review_status) : plan.eligibility === "eligible" ? "Package not yet prepared" : "No corrective review required"}</p>
					<p><strong>Further evidence:</strong> {plan.eligibility === "monitoring_sufficient" ? "Cause remains unknown; monitor for recurrence" : plan.eligibility === "no_action_required" ? "No additional evidence required for this signal" : !plan.approval_ready ? "Required before approval" : plan.missing_information.length ? "Recorded as informational uncertainty" : "Not currently required"}</p>
				</div>
			)}
		</section>
	);
}

function EvidenceLinks({
	ids,
	onOpenEvidence,
	labels,
}: {
	ids: string[];
	onOpenEvidence: (id: string) => void;
	labels?: Record<string, string>;
}) {
	return ids.length ? (
		<div className="refs">
			{[...new Set(ids)].map((id, index) => (
				<button
					key={id}
					type="button"
					title={`Open ${labels?.[id] || `cited investigation evidence ${index + 1}`}`}
					onClick={() => onOpenEvidence(id)}
				>
					<FileText /> {labels?.[id] || `Evidence ${String(index + 1).padStart(2, "0")}`}
				</button>
			))}
		</div>
	) : (
		<p>No evidence reference is attached.</p>
	);
}

export function Level2Panel({
	investigationId,
	onOpenEvidence,
}: {
	investigationId: string;
	onOpenEvidence: (id: string) => void;
}) {
	const [plan, setPlan] = useState<Level2Plan | null>(null);
	const [pkg, setPackage] = useState<ApprovalPackage | null>(null);
	const [versions, setVersions] = useState<ApprovalPackage[]>([]);
	const [section, setSection] = useState("remediation");
	const [reviewer, setReviewer] = useState("");
	const [comments, setComments] = useState("");
	const [busy, setBusy] = useState(false);
	const [error, setError] = useState("");
	const [message, setMessage] = useState("");
	const [printable, setPrintable] = useState("");
	const [tick, refresh] = useState(0);

	useEffect(() => {
		let active = true;
		setPlan(null);
		setPackage(null);
		setVersions([]);
		setError("");
		Promise.all([
			request<Level2Plan>(`/investigations/${investigationId}/remediation`),
			request<ApprovalPackage[]>(`/approval-packages?investigation_id=${investigationId}`),
		])
			.then(async ([nextPlan, packages]) => {
				const nextPackage = packages[0] || null;
				const history = nextPackage
					? await request<ApprovalPackage[]>(
							`/approval-packages/${nextPackage.package_id}/versions`,
						)
					: [];
				if (!active) return;
				setPlan(nextPlan);
				setPackage(nextPackage);
				setVersions(history);
			})
			.catch((reason: unknown) => {
				if (active)
					setError(
						reason instanceof Error
							? reason.message
							: "Level 2 could not be loaded.",
					);
			});
		return () => {
			active = false;
		};
	}, [investigationId, tick]);

	async function review(action: "approve" | "reject" | "request_revision") {
		if (!pkg) return;
		if (action !== "approve" && comments.trim().length < 3) {
			setError("Add a short explanation before rejecting or requesting revision.");
			return;
		}
		setBusy(true);
		setError("");
		setMessage("");
		try {
			const updated = await request<ReviewResult>(
				`/approval-packages/${pkg.package_id}/review`,
				{
					method: "POST",
					body: JSON.stringify({
						expected_version: pkg.version,
						action,
						reviewer: reviewer.trim() || null,
						comments: comments.trim() || null,
					}),
				},
			);
			setPackage(updated.package);
			setComments("");
			setMessage(updated.message);
			try {
				setVersions(
					await request<ApprovalPackage[]>(
						`/approval-packages/${updated.package.package_id}/versions`,
					),
				);
			} catch {
				setError("The decision was recorded, but package version history could not be refreshed.");
			}
		} catch (reason) {
			setError(
				reason instanceof Error ? reason.message : "Review decision was not recorded.",
			);
		} finally {
			setBusy(false);
		}
	}

	async function createPackage() {
		setBusy(true);
		setError("");
		setMessage("");
		try {
			const nextPackage = await request<ApprovalPackage>(
				`/investigations/${investigationId}/approval-packages`,
				{ method: "POST", body: JSON.stringify({}) },
			);
			setPackage(nextPackage);
			setVersions(await request<ApprovalPackage[]>(
				`/approval-packages/${nextPackage.package_id}/versions`,
			));
			setMessage("Approval package prepared from the persisted investigation snapshot.");
		} catch (reason) {
			setError(reason instanceof Error ? reason.message : "Approval package could not be prepared.");
		} finally {
			setBusy(false);
		}
	}

	async function exportPackage(format: "json" | "markdown") {
		if (!pkg) return;
		setBusy(true);
		setError("");
		try {
			const response = await fetch(
				`/approval-packages/${pkg.package_id}/export?format=${format}`,
			);
			if (!response.ok) throw new Error("The package export is unavailable.");
			const text = format === "json" ? JSON.stringify(await response.json(), null, 2) : await response.text();
			const url = URL.createObjectURL(
				new Blob([text], { type: format === "json" ? "application/json" : "text/markdown" }),
			);
			const link = document.createElement("a");
			link.href = url;
			link.download = `approval-package-v${pkg.version}.${format === "json" ? "json" : "md"}`;
			link.click();
			URL.revokeObjectURL(url);
		} catch (reason) {
			setError(reason instanceof Error ? reason.message : "Export failed.");
		} finally {
			setBusy(false);
		}
	}

	async function printPackage() {
		if (!pkg) return;
		setBusy(true);
		setError("");
		try {
			const response = await fetch(
				`/approval-packages/${pkg.package_id}/export?format=markdown`,
			);
			if (!response.ok) throw new Error("The printable package is unavailable.");
			setPrintable(await response.text());
			window.requestAnimationFrame(() => window.print());
		} catch (reason) {
			setError(reason instanceof Error ? reason.message : "Print view could not be prepared.");
		} finally {
			setBusy(false);
		}
	}

	if (!plan)
		return (
			<section className="panel stack" aria-live="polite">
				<h2>Remediation and human review</h2>
				{error ? (
					<>
						<p role="alert" className="warning">{error}</p>
						<button type="button" onClick={() => refresh((n) => n + 1)}>
							<RefreshCw /> Retry Level 2
						</button>
					</>
				) : <p>Preparing evidence-grounded review information…</p>}
			</section>
		);
	if (!pkg)
		return (
			<section className="panel stack" aria-live="polite">
				<div className="between"><div><h2>Remediation and human review</h2><p>{plan.reason}</p></div><Link to={`/report/${investigationId}/overview`}>Back to investigation</Link></div>
				<p><strong>Approval readiness:</strong> {plan.approval_ready ? "Eligible for review" : plan.eligibility === "no_action_required" ? "No corrective review required" : "Insufficient evidence or prerequisites"}</p>
				{plan.recommendation && <><h3>{plan.recommendation.title}</h3><dl className="details"><dt>Target</dt><dd>{plan.recommendation.target_resource}</dd><dt>Affected component</dt><dd>{plan.recommendation.affected_component}</dd><dt>Verified problem</dt><dd>{plan.recommendation.verified_problem}</dd><dt>Proposed change</dt><dd>{plan.recommendation.proposed_change}</dd><dt>Technical justification</dt><dd>{plan.recommendation.technical_justification}</dd></dl><h3>Supporting evidence</h3><EvidenceLinks ids={plan.recommendation.evidence_ids} onOpenEvidence={onOpenEvidence} /></>}
				{plan.eligibility_reasons.length > 0 && <><h3>Blocking requirements</h3>{bullets(plan.eligibility_reasons)}</>}
				{plan.missing_information.length > 0 && <><h3>Recorded uncertainty</h3>{bullets(plan.missing_information)}</>}
				{plan.validation && <><h3>Validation approach</h3>{bullets(plan.validation.before_change)}{bullets(plan.validation.after_change)}</>}
				{plan.rollback && <><h3>Rollback considerations</h3><p>{plan.rollback.prior_state}</p>{bullets(plan.rollback.prerequisites)}</>}
				<div className="row"><button className="primary" type="button" disabled={busy} onClick={() => void createPackage()}><FileText /> Prepare approval package</button><span className="muted">This creates a review record only. It does not apply any operational change.</span></div>
				{error && <p role="alert" className="warning">{error}</p>}
				{message && <p role="status" className="success">{message}</p>}
			</section>
		);

	const rec = plan.recommendation;
	const tabs = [
		["remediation", "Remediation"],
		["risk", "Risk and impact"],
		["validation", "Validation and rollback"],
		["approval", "Approval package"],
	] as const;
	return (
		<div className="stack level2-panel">
			<section className="panel stack">
				<div className="between">
					<div>
						<h2>Level 2 · Human review</h2>
						<p>{pkg.read_only_statement}</p>
					</div>
					<div className="row">
						<span className={`tone ${plan.risk_level}`}>Remediation risk: {readable(plan.risk_level)}</span>
						<span className="badge">{readable(pkg.review_status)}</span>
					</div>
				</div>
				<div className="tabs" role="tablist" aria-label="Level 2 sections">
					{tabs.map(([key, title]) => (
						<button
							key={key}
							type="button"
							role="tab"
							aria-selected={section === key}
							className={section === key ? "active" : ""}
							onClick={() => setSection(key)}
						>
							{title}
						</button>
					))}
				</div>
				{error && <p role="alert" className="warning">{error}</p>}
				{message && <p role="status" className="success">{message}</p>}
			</section>

			{section === "remediation" && (
				<section className="panel stack">
					<h2>Recommendation</h2>
					{rec ? (
						<>
							<h3>{rec.title}</h3>
							<p>{rec.objective}</p>
							<dl className="details">
								<dt>Target</dt><dd>{rec.target_resource}</dd>
								<dt>Affected component</dt><dd>{rec.affected_component}</dd>
								<dt>Verified problem</dt><dd>{rec.verified_problem}</dd>
								<dt>Proposed change</dt><dd>{rec.proposed_change}</dd>
								<dt>Technical justification</dt><dd>{rec.technical_justification}</dd>
								<dt>Expected outcome</dt><dd>{rec.expected_outcome}</dd>
								<dt>Confidence</dt><dd>{readable(rec.confidence)}</dd>
							</dl>
							<h3>Change preview</h3>
							<div className="grid two">
								<div><strong>Observed current state</strong><p>{rec.preview.current_state}</p></div>
								<div><strong>Proposed state</strong><p>{rec.preview.proposed_state}</p></div>
							</div>
							<p>{rec.preview.reason}{rec.preview.conceptual_only ? " Exact values require confirmation before any change." : ""}</p>
							<h3>Preconditions</h3>{bullets(rec.preconditions)}
							<h3>Evidence</h3><EvidenceLinks ids={rec.evidence_ids} onOpenEvidence={onOpenEvidence} />
							{rec.alternatives.length > 0 && <><h3>Alternatives</h3>{rec.alternatives.map((alt) => <article className="subpanel stack" key={alt.title}><h4>{alt.title}</h4><p>{alt.approach}</p><p>Target: {alt.target_resource} · Reversibility: {alt.reversibility}</p><p>Advantages</p>{bullets(alt.advantages)}<p>Trade-offs</p>{bullets([...alt.disadvantages, ...alt.risks])}<EvidenceLinks ids={alt.evidence_ids} onOpenEvidence={onOpenEvidence} /></article>)}</>}
							<h3>Why this proposal is preferred</h3><p>{rec.preferred_rationale}</p>
						</>
					) : (
						<div className="notice"><AlertTriangle /><div><strong>{plan.eligibility === "no_action_required" ? "No corrective action required." : readable(plan.eligibility)}</strong><p>{plan.reason}</p></div></div>
					)}
					{plan.additional_checks.length > 0 && <><h3>Additional diagnostic checks</h3>{bullets(plan.additional_checks)}</>}
					{(plan.missing_information.length > 0 || rec?.uncertainty.length) && <><h3>Open questions</h3>{bullets(uniqueText([...(plan.missing_information || []), ...(rec?.uncertainty || [])]))}</>}
				</section>
			)}

			{section === "risk" && (
				<div className="grid two">
					<section className="panel stack"><h2>Risk introduced by the proposed change</h2>{plan.risks.length ? plan.risks.map((risk, index) => <article className="subpanel stack" key={`${risk.category}-${index}`}><div className="between"><strong>{readable(risk.category)}</strong><span className={`tone ${risk.severity}`}>{readable(risk.severity)}</span></div><p>{risk.description}</p><p>{risk.applicability} {risk.consequence}</p><p><strong>Mitigation:</strong> {risk.mitigation}</p>{risk.assumption && <p><strong>Assumption:</strong> {risk.assumption}</p>}<EvidenceLinks ids={risk.evidence_ids} onOpenEvidence={onOpenEvidence} /></article>) : <p>No material change risk is identified.</p>}</section>
					<section className="panel stack"><h2>Impact</h2><h3>Current confirmed impact</h3>{bullets(plan.impact.current_confirmed)}<h3>Expected benefit</h3>{bullets(plan.impact.expected_benefit)}<h3>Potential negative impact</h3>{bullets(plan.impact.potential_negative)}<h3>Directly affected resources</h3>{bullets(plan.impact.directly_affected)}<h3>Potential downstream resources</h3>{bullets(plan.impact.potential_downstream)}<h3>Resources requiring validation</h3>{bullets(plan.impact.requiring_validation)}<h3>Unknown impact</h3>{bullets(plan.impact.unknowns)}</section>
				</div>
			)}

			{section === "validation" && (
				<div className="grid two">
					<section className="panel stack"><h2>Human validation plan</h2>{plan.validation ? <><h3>Before-change checks</h3>{bullets(plan.validation.before_change)}<h3>After-change checks</h3>{bullets(plan.validation.after_change)}<h3>Success criteria</h3>{bullets(plan.validation.success_criteria)}<h3>Failure criteria</h3>{bullets(plan.validation.failure_criteria)}</> : <p>Validation steps will be proposed after sufficient evidence supports a recommendation.</p>}</section>
					<section className="panel stack"><h2>Rollback considerations</h2>{plan.rollback ? <><div className="notice"><ShieldCheck /><div><strong>{readable(plan.rollback.reversibility)}</strong><p>{plan.rollback.prior_state}</p></div></div><h3>Prerequisites</h3>{bullets(plan.rollback.prerequisites)}<h3>Rollback triggers</h3>{bullets(plan.rollback.triggers)}<h3>Restoration procedure</h3>{bullets(plan.rollback.restoration)}<h3>Post-rollback verification</h3>{bullets(plan.rollback.verification)}<h3>Residual risk</h3><p>{plan.rollback.residual_risk}</p>{bullets(plan.rollback.limitations)}</> : <p>Rollback steps cannot be safely specified until a supported change is available.</p>}</section>
				</div>
			)}

			{section === "approval" && (
				<section className="panel stack">
					<div className="between"><div><h2>Approval package · Version {pkg.version}</h2><p>Created {stamp(pkg.created_at)}</p></div><div className="row"><button type="button" disabled={busy} onClick={() => void exportPackage("json")}><Download /> JSON</button><button type="button" disabled={busy} onClick={() => void exportPackage("markdown")}><Download /> Markdown</button><button type="button" disabled={busy} onClick={() => void printPackage()}><FileText /> Print package</button><button type="button" disabled={busy} onClick={() => refresh((n) => n + 1)}><RefreshCw /> Refresh</button></div></div>
					<div className="notice"><ShieldCheck /><div><strong>Human review is the final workflow stage.</strong><p>{pkg.read_only_statement}</p></div></div>
					<details className="approval-summary"><summary>Executive summary</summary><p>{pkg.executive_summary || plan.reason}</p></details>
					<h3>Original signal</h3><p>{readable(pkg.original_signal.resource_id)} · {pkg.original_signal.message}</p>
					<dl className="details"><dt>Investigation result</dt><dd>{readable(pkg.investigation_outcome)}</dd><dt>Incident severity</dt><dd>{readable(pkg.severity)}</dd><dt>Root cause</dt><dd>{pkg.root_cause || "Not verified from available evidence"}</dd><dt>Failure domains</dt><dd>{pkg.failure_domains.map(readable).join(", ") || "Not established"}</dd><dt>Diagnosis confidence</dt><dd>{readable(pkg.diagnosis_confidence)}</dd><dt>Package status</dt><dd>{readable(pkg.review_status)}</dd></dl>
					{pkg.causal_chain.length > 0 && <><h3>Verified causal chain</h3>{pkg.causal_chain.map((claim, index) => { const claimId = pkg.causal_claim_ids?.[index]; const evidenceIds = claimId ? pkg.causal_claim_evidence?.[claimId] || [] : []; const isRawId = /^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i.test(claim); return <article className="subpanel stack" key={claimId || `${claim}-${index}`}><p>{isRawId ? "Verified causal claim" : claim}</p>{isRawId && <Link to={`/report/${investigationId}/overview`}>Open the investigation causal chain</Link>}<EvidenceLinks ids={evidenceIds} onOpenEvidence={onOpenEvidence} labels={pkg.evidence_labels} /></article>; })}</>}
					<h3>Supporting evidence</h3><EvidenceLinks ids={pkg.supporting_evidence} onOpenEvidence={onOpenEvidence} labels={pkg.evidence_labels} />
					{pkg.contradictory_evidence.length > 0 && <><h3>Contradictory evidence</h3><EvidenceLinks ids={pkg.contradictory_evidence} onOpenEvidence={onOpenEvidence} labels={pkg.evidence_labels} /></>}
					<h3>Missing information</h3>{bullets(pkg.missing_information)}
					<h3>Safety checks</h3>{plan.safety_checks.map((check) => <p key={check.name}><span className={`tone ${check.passed ? "low" : "unknown"}`}>{check.passed ? "Passed" : "Needs review"}</span> · {check.name}: {check.detail}</p>)}
					{!pkg.plan.approval_ready && <><h3>Why approval is unavailable</h3>{bullets(pkg.plan.eligibility_reasons, "This package is not eligible for approval under the backend readiness check.")}</>}
					<h3>Decision history</h3>{pkg.decision_history.length ? pkg.decision_history.map((decision) => <article className="subpanel stack" key={decision.decision_id}><p><strong>{readable(decision.action)}</strong> · {decision.reviewer || "Reviewer not identified"} · {stamp(decision.decided_at)}</p><p>Status: {readable(decision.previous_status)} → {readable(decision.current_status)}</p>{decision.comments && <p>{decision.comments}</p>}</article>) : <p>No human decision has been recorded.</p>}
					<h3>Package version history</h3>{versions.map((version) => <article className="subpanel" key={version.package_id}><strong>Version {version.version}</strong> · {readable(version.review_status)} · {stamp(version.created_at)}{version.material_changes?.length ? bullets(version.material_changes) : null}</article>)}
					{Object.keys(pkg.investigation_usage).length > 0 && <><h3>Investigation usage</h3><dl className="details">{Object.entries(pkg.investigation_usage).flatMap(([key, value]) => [<dt key={`${key}-term`}>{readable(key)}</dt>, <dd key={`${key}-value`}>{String(value)}</dd>])}</dl></>}
					{pkg.review_status === "revision_requested" && <div className="notice"><AlertTriangle /><div><strong>Revision requested. The previous package has been preserved.</strong><p>Reviewer feedback: {pkg.decision_history.at(-1)?.comments || "No feedback recorded."}</p><p>A new version is generated only when the persisted evidence supports a material change to the recommendation.</p></div></div>}
					{pkg.review_status === "pending_review" && (
						<div className="stack review-form">
							<label>Reviewer name (optional)<input value={reviewer} onChange={(event) => setReviewer(event.target.value)} maxLength={200} /></label>
							<label>Reviewer feedback<textarea value={comments} onChange={(event) => setComments(event.target.value)} maxLength={4000} rows={4} /></label>
							<div className="row"><button className="primary" type="button" disabled={busy || !pkg.plan.approval_ready} onClick={() => void review("approve")}><Check /> Approve recommendation</button><button type="button" disabled={busy || comments.trim().length < 3} onClick={() => void review("reject")}>Reject</button><button type="button" disabled={busy || comments.trim().length < 3} onClick={() => void review("request_revision")}>Request revision</button></div>
						</div>
					)}
					<p className="muted">Approval records a human decision only. It does not execute, deploy or apply any change.</p>
				</section>
			)}
			{printable && <pre className="print level2-print">{printable}</pre>}
		</div>
	);
}
