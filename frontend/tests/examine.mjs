import assert from "node:assert/strict";
import { mkdir, writeFile, readFile } from "node:fs/promises";
import { chromium } from "playwright";

// Run against a separate local server with a disposable database and no model credentials.
const base = process.env.NEXUS_TEST_URL || "http://127.0.0.1:8019";
const capture = process.argv.includes("--capture");
const output = "../docs/submission";
const browser = await chromium.launch({ channel: "chrome" });
const p = await browser.newPage({
	viewport: { width: 1440, height: 900 },
	reducedMotion: "reduce",
});
p.setDefaultTimeout(6000);
const errors = [],
	expected = [];
let testingFailure = false;
function logError(message) {
	(testingFailure ? expected : errors).push(message);
}
p.on("pageerror", (e) => errors.push(e.message));
p.on("console", (m) => {
	if (m.type() === "error") logError(m.text());
});
p.on("response", (r) => {
	if (r.status() >= 400) logError(`${r.status()} ${r.url()}`);
});
p.on("requestfailed", (r) => logError(`${r.failure().errorText} ${r.url()}`));
const el = (s) => p.locator(s);
const button = (name) => p.getByRole("button", { name, exact: true });
const nav = (text) => el("aside a").filter({ hasText: text }).click();
const tab = async (name) => {
	await el(`.tabs a[href$="/${name}"]`).click();
	await el(`.tabs a.active[href$="/${name}"]`).waitFor();
};
const api = async (route) => {
	const r = await p.request.get(base + route);
	assert.equal(r.status(), 200);
	return r.json();
};
const fit = async () =>
	assert(
		await p.evaluate(
			() => document.documentElement.scrollWidth <= window.innerWidth,
		),
		`Overflow ${p.url()} ${p.viewportSize().width}`,
	);
async function shot(name, area = p) {
	await fit();
	if (capture) {
		await p.evaluate(() => document.fonts.ready);
		await area.screenshot({
			path: `${output}/screenshots/${name}.png`,
			animations: "disabled",
		});
	}
}
async function filters() {
	for (const select of await el(".filters select").all()) {
		if ((await select.locator("option").count()) > 1) {
			await select.selectOption({ index: 1 });
			await select.selectOption({ index: 0 });
		}
	}
}
async function exportFile(label) {
	await button("Export").click();
	const download = p.waitForEvent("download");
	await button(label).click();
	return readFile(await (await download).path(), "utf8");
}
const id = () => p.url().split("/")[5];
const clickNew = async () => {
	await el("header .primary").click();
	await el(".scenario").first().waitFor();
};
const start = async (button) => {
	await button.click();
	await el(".finding").waitFor();
};
try {
	if (capture)
		for (const dir of ["sample-reports", "investigation-traces", "screenshots"])
			await mkdir(`${output}/${dir}`, { recursive: true });
	assert.equal((await api("/health")).status, "ok");
	assert.equal((await api("/runtime")).ai_configured, false);
	if (capture)
		assert.equal(
			(await api("/investigations")).length,
			0,
			"Use a fresh disposable database for screenshots",
		);
	await p.goto(base);
	await p.getByText("Connected", { exact: true }).waitFor();
	await el(".metrics").waitFor();
	if (capture) await shot("empty-dashboard");
	await button("Toggle sidebar").click();
	await button("Toggle sidebar").click();
	await button("Refresh history").click();
	await el(".metrics").waitFor();
	const cases = [
		"schema",
		"upstream",
		"permission",
		"deployment",
		"false-alarm",
		"insufficient",
	];
	const scenarioTitles = {
		schema: "Shipment transformation",
		upstream: "Pipeline interruption",
		permission: "Service access",
		deployment: "Routing deployment regression",
		"false-alarm": "Availability alert",
		insufficient: "Quiet telemetry",
	};
	const ids = [];
	for (const [i, name] of cases.entries()) {
		await clickNew();
		assert.equal(await el(".scenario").count(), 8);
		assert(await el("option[value=ai_assisted]").isDisabled());
		if (i === 0) await shot("new-investigation");
		await start(
			el(".scenario")
				.filter({ hasText: scenarioTitles[name] })
				.getByRole("button", { name: "Start investigation" }),
		);
		const item = id();
		ids.push(item);
		const route = `/investigations/${item}`;
		const report = await api(route);
		const trace = await api(`${route}/trace`);
		const facts = await api(`${route}/evidence`);
		const finding = await el(".finding").innerText();
		console.log(
			name,
			finding.slice(0, 150),
			trace.calls.length,
			report.execution.usage,
		);
		assert.equal(
			report.incident_status,
			[
				"confirmed",
				"confirmed",
				"confirmed",
				"confirmed",
				"false_alarm",
				"inconclusive",
			][i],
		);
		assert.equal(trace.reasoning_mode, "offline_deterministic");
		assert(trace.calls.length > 0);
		assert(
			facts.every((f) =>
				trace.calls.some((c) => c.tool_call_id === f.tool_call_id),
			),
		);
		const json = await exportFile("JSON report");
		const md = await exportFile("Markdown");
		assert.deepEqual(JSON.parse(json), report);
		assert(
			!md.includes(item),
			"Human-readable export should not expose internal investigation IDs",
		);
		assert.match(md, /## Assessment/);
		assert.doesNotMatch(md, /^\s*\{\s*"/m);
		if (name === "false-alarm")
			assert.match(md, /\*\*Root cause:\*\* Not applicable/);
		assert(
			!JSON.stringify({ md, json, trace, facts }).includes(
				"synthetic-mask-check",
			),
		);
		if (capture) {
			await writeFile(`${output}/sample-reports/${name}.json`, `${json}\n`);
			await writeFile(
				`${output}/sample-reports/${name}.md`,
				`${md.trimEnd()}\n`,
			);
			await writeFile(
				`${output}/investigation-traces/${name}.json`,
				`${JSON.stringify(trace, null, 2)}\n`,
			);
		}
		if (i === 0) {
			assert.match(finding, /zone was removed/);
			await shot("overview");
			await tab("workflow");
			assert((await el(".workflow-step").count()) > 0);
			await button("Next step").click();
			await button("Previous step").click();
			await p.getByLabel("Playback speed").selectOption("2");
			await button("Play").click();
			await button("Pause").waitFor();
			assert.match(
				await el("main").innerText(),
				/Recorded investigation replay/,
			);
			await shot("workflow-replay");
			await tab("overview");
			await p.emulateMedia({ media: "print" });
			assert(await el(".print").isVisible());
			assert(!(await el(".print").innerText()).includes(item));
			await p.emulateMedia({ media: "screen" });
			await shot(
				"causal-chain",
				el("section").filter({ hasText: "Causal chain" }).first(),
			);
			await el(".finding .refs button").first().click();
			await el("dialog").waitFor();
			await button("Copy").click();
			await button("Copied").waitFor();
			await p.keyboard.press("Escape");
			await tab("evidence");
			await filters();
			await p.getByLabel("Event minute UTC").fill("2026-04-01T10:59");
			assert.equal(await el("tbody tr").count(), 1);
			await p.getByLabel("Event minute UTC").fill("");
			const search = p.getByLabel("Search evidence");
			await search.fill("no-match");
			assert.equal(await el("tbody tr").count(), 0);
			await search.fill("");
			await p.keyboard.press("Tab");
			await shot("evidence");
			await el("tbody button").first().click();
			assert.doesNotMatch(
				await el("dialog").innerText(),
				/\b[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}\b/i,
			);
			assert.doesNotMatch(await el("dialog").innerText(), /\b[0-9a-f]{64}\b/i);
			await shot("evidence-detail");
			await button("Close evidence").click();
			await tab("timeline");
			await filters();
			await el(".event").first().waitFor();
			await shot("timeline");
			await tab("hypotheses");
			await shot("hypotheses");
			await tab("trace");
			await shot("trace");
			await tab("dependencies");
			await p.waitForFunction(
				(expected) =>
					(document.querySelectorAll(".react-flow__edge").length === expected &&
						(expected > 0 ||
							document.body.innerText.includes("No dependency edges recorded"))),
				report.dependency_edges.length,
			);
			assert.equal(
				await el(".react-flow__edge").count(),
				report.dependency_edges.length,
			);
			if (!report.dependency_edges.length) {
				await p.getByText("No dependency edges recorded").waitFor();
			}
		}
		if (i === 1) {
			assert(report.diagnosis.proximate_cause);
			await tab("dependencies");
			await el(".react-flow").waitFor();
			assert.equal(
				await el(".react-flow__node").count(),
				report.dependency_nodes.length,
			);
			assert.equal(
				await el(".react-flow__edge").count(),
				report.dependency_edges.length,
			);
			await el(".react-flow__node").last().click();
			for (const b of await el(".react-flow__controls button").all())
				await b.click();
			await p.waitForTimeout(350);
			await shot("dependencies");
		}
		if (i === 2) {
			assert.match(finding, /authorization failure/i);
			await el(".finding .refs button").first().click();
			await p.getByText(/Masking applied|Sanitized record/).waitFor();
			assert.doesNotMatch(
				await el("dialog").innerText(),
				/synthetic-mask-check/,
			);
			await button("Close evidence").click();
		}
		if (name === "false-alarm" || name === "insufficient") {
			assert(!report.diagnosis.root_cause_description);
			assert.match(
				finding,
				name === "false-alarm" ? /False alarm/ : /Root cause undetermined/,
			);
			if (name === "insufficient")
				assert.match(await el("main").innerText(), /Missing evidence/);
		}
	}
	await nav("Dashboard");
	await el("tbody tr").first().waitFor();
	await shot("dashboard", el("body"));
	await el("tbody a").first().click();
	await el(".finding").waitFor();
	assert.equal(id(), ids.at(-1));
	await clickNew();
	await p.getByRole("tab", { name: "Custom investigation" }).click();
	await el("form textarea").waitFor();
	await button("Start investigation").click();
	await el("[role=alert]").waitFor();
	await el("textarea").fill("Transformation stopped updating");
	await start(button("Start investigation"));
	assert.equal(
		(await api(`/investigations/${id()}`)).original_signal.message,
		"Transformation stopped updating",
	);
	await clickNew();
	await p.getByRole("tab", { name: "Custom investigation" }).click();
	await el("form textarea").fill("Uploaded log indicates a failed request");
	await el('input[name="resource_id"]').fill("hub");
	await el('input[name="timestamp"]').fill("2026-04-01T11:00");
	await p.getByLabel("Select evidence files").setInputFiles({
		name: "application-errors.csv",
		mimeType: "text/csv",
		buffer: Buffer.from(
			"timestamp,resource,level,message\n2026-04-01T11:01:00Z,hub,ERROR,request failed\n",
		),
	});
	await button("Validate evidence").click();
	await el(".upload-validation").getByText("1 accepted · 0 rejected", { exact: true }).waitFor();
	await start(button("Start uploaded investigation"));
	const uploadedEvidence = await api(`/investigations/${id()}/evidence`);
	assert(uploadedEvidence.some((item) => item.ingestion === "uploaded"));
	await clickNew();
	await el(".actions select").selectOption("simulated_ai");
	await start(el(".scenario button").first());
	const sim = await api(`/investigations/${id()}/trace`);
	assert.equal(sim.reasoning_mode, "simulated_ai");
	console.log("simulated", sim.calls.length, sim.execution.usage);
	await nav("History");
	await filters();
	if (await button("Next").count()) {
		await button("Next").click();
		await button("Previous").click();
	}
	await p.getByLabel("Search history").fill(ids[0]);
	await el("tbody a").first().click();
	await el(".finding").waitFor();
	assert.equal(id(), ids[0]);
	await tab("evidence");
	await p.reload();
	await el("tbody button").first().waitFor();
	await tab("timeline");
	await p.goBack();
	await el("tbody button").first().waitFor();
	await p.goForward();
	await el(".event").first().waitFor();
	await p.getByLabel("Select investigation").selectOption(ids[1]);
	await nav("Dependency graph");
	await el(".react-flow").waitFor();
	await nav("Runtime status");
	await button("Check again").click();
	await p.getByText("Connected", { exact: true }).waitFor();
	await nav("Documentation");
	await p.getByText("Reading a report").waitFor();
	for (const [width, height] of [
		[1366, 768],
		[1280, 720],
		[768, 1024],
		[390, 844],
	]) {
		await p.setViewportSize({ width, height });
		await p.goto(`${base}/#/`);
		await el(".metrics").waitFor();
		await fit();
		if (width === 390) {
			await button("Open navigation").click();
			await nav("History");
			await el("tbody a").first().waitFor();
			await fit();
		}
		await clickNew();
		await fit();
		await p.goto(`${base}/#/report/${ids[1]}/overview`);
		await el(".finding").waitFor();
		await fit();
		if (width === 390) await shot("mobile");
		for (const t of [
			"workflow",
			"evidence",
			"timeline",
			"hypotheses",
			"trace",
			"dependencies",
		]) {
			await tab(t);
			if (t === "dependencies") await el(".react-flow").waitFor();
			await fit();
		}
	}
	const retryReport = await api(`/investigations/${ids[0]}`);
	let liveAttempts = 0;
	testingFailure = true;
	await p.route("**/live/status", (route) =>
		route.fulfill({
			status: 200,
			contentType: "application/json",
			body: JSON.stringify({
				configured: true,
				status: "connected",
				resource: "hub",
				recent_observations: 1,
				rejected_records: 0,
			}),
		}),
	);
	await p.route("**/live/observations", (route) =>
		route.fulfill({
			status: 200,
			contentType: "application/json",
			body: JSON.stringify({
				status: "connected",
				resource: "hub",
				rejected_records: 0,
				observations: [
					{
						source: "configured-live-log",
						resource: "hub",
						timestamp: "2026-04-01T11:01:00Z",
						message: "Synthetic retry test failure",
						severity: "error",
					},
				],
			}),
		}),
	);
	await p.route("**/live/investigations**", (route) => {
		liveAttempts += 1;
		return liveAttempts === 1
			? route.fulfill({ status: 503, body: "Synthetic investigation failure" })
			: route.fulfill({
					status: 201,
					contentType: "application/json",
					body: JSON.stringify(retryReport),
				});
	});
	await p.goto(`${base}/#/new?view=live`);
	await p.locator(".live-status").getByText("Connected", { exact: true }).waitFor();
	await p.getByRole("button", { name: "Start monitoring" }).click();
	await p.locator(".live-status").getByText("Investigation failed", { exact: true }).waitFor();
	assert.equal(
		await p.locator(".live-status").getByText("Source unavailable", { exact: true }).count(),
		0,
	);
	await p.waitForURL(/#\/report\//, { timeout: 12_000 });
	assert(liveAttempts >= 2, "a failed live investigation should retry the unprocessed event");
	await p.unroute("**/live/status");
	await p.unroute("**/live/observations");
	await p.unroute("**/live/investigations**");
	testingFailure = true;
	await p.goto(
		`${base}/#/report/00000000-0000-4000-8000-000000000000/overview`,
	);
	await p.getByText(/Investigation or evidence not found/).waitFor();
	await p.route("**/health", (route) =>
		route.fulfill({ status: 503, body: "Offline" }),
	);
	await p.goto(`${base}/#/`);
	await p.reload();
	await p.getByText("Offline", { exact: true }).waitFor();
	await p.unroute("**/health");
	await button("Retry").click();
	await p.getByText("Connected", { exact: true }).waitFor();
	console.log("Expected error responses", expected);
	assert(
		expected.some((x) => x.startsWith("503 ")) &&
			expected.some((x) => x.startsWith("404 ")),
	);
	assert.deepEqual(errors, []);
	console.log("Passed all journeys", browser.version());
} catch (e) {
	console.error(p.url(), (await el("body").innerText()).slice(-650), errors);
	await p.screenshot({ path: "test-results/failure.png" });
	throw e;
} finally {
	await browser.close();
}
