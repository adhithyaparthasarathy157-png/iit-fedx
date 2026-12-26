import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { chromium } from "playwright";

const base = process.env.NEXUS_TEST_URL || "http://127.0.0.1:8020";
const browser = await chromium.launch({ channel: "chrome" });
const page = await browser.newPage({
	viewport: { width: 1440, height: 900 },
	reducedMotion: "reduce",
});
page.setDefaultTimeout(10_000);
const errors = [];
page.on("pageerror", (error) => errors.push(error.message));
page.on("console", (message) => {
	if (message.type() === "error") errors.push(message.text());
});

async function json(route) {
	const response = await page.request.get(`${base}${route}`);
	assert.equal(response.status(), 200, `${route} should return HTTP 200`);
	return response.json();
}

async function download(name) {
	const pending = page.waitForEvent("download");
	await page.getByRole("button", { name, exact: true }).click();
	return pending;
}

try {
	const health = await json("/health");
	assert.equal(health.status, "ok");
	const created = await page.request.post(`${base}/demos/schema`);
	assert.equal(created.status(), 201);
	const report = await created.json();
	const id = report.investigation_id;
	const before = await json(`/investigations/${id}`);
	await page.goto(`${base}/#/report/${id}/overview`);
	await page.getByRole("heading", { name: "Remediation readiness" }).waitFor();
	await page.getByText(/Originating cause verified/).waitFor();
	await page.getByRole("link", { name: "Open review workspace" }).click();
	await page.getByRole("heading", { name: "Remediation and human review" }).waitFor();
	await page.getByText("Reintroduce zone in landing.shipments", { exact: true }).waitFor();
	assert.deepEqual(await json(`/approval-packages?investigation_id=${id}`), []);
	await page.getByRole("button", { name: "Prepare approval package" }).click();
	await page.getByText("Approval package prepared from the persisted investigation snapshot.").waitFor();
	await page.getByText("Validation and rollback", { exact: true }).click();
	await page.getByText("Human validation plan", { exact: true }).waitFor();
	await page.getByText("Rollback considerations", { exact: true }).waitFor();
	await page.getByText("Approval package", { exact: true }).click();
	await page.getByRole("heading", { name: /Approval package · Version 1/ }).waitFor();
	await page.getByText(/No operational changes are applied/).first().waitFor();
	const jsonFile = await download("JSON");
	const packageJson = JSON.parse(await readFile(await jsonFile.path(), "utf8"));
	assert.equal(packageJson.investigation_id, id);
	assert.equal(packageJson.version, 1);
	const markdownFile = await download("Markdown");
	const markdown = await readFile(await markdownFile.path(), "utf8");
	assert.match(markdown, /## Validation plan/);
	assert.match(markdown, /## Rollback considerations/);
	assert.match(markdown, /No operational changes have been applied/);
	await page.evaluate(() => {
		window.print = () => {
			document.documentElement.dataset.printed = "true";
		};
	});
	await page.getByRole("button", { name: "Print package" }).click();
	await page.waitForFunction(() => document.documentElement.dataset.printed === "true");
	assert.match(await page.locator(".level2-print").innerText(), /Rollback considerations/);
	await page.getByRole("button", { name: "Approve recommendation" }).click();
	await page.getByRole("status").getByText(
		"Recommendation approved. No operational changes have been applied.",
	).waitFor();
	const approved = await json(`/approval-packages/${packageJson.package_id}`);
	assert.equal(approved.review_status, "approved");
	assert.equal(approved.decision_history.length, 1);
	assert.deepEqual(await json(`/investigations/${id}`), before);

	await page.getByRole("link", { name: "Workflow replay" }).click();
	await page.getByRole("button", { name: /Human approved recommendation/ }).click();
	await page.getByText(/Human review decision:.*No operational change was applied/).waitFor();

	const events = await json(`/investigations/${id}/level2-events`);
	assert.equal(events.at(-1).stage, "human_approved");
	assert.equal(events.at(-1).actor, "human");
	const duplicate = await page.request.post(
		`${base}/approval-packages/${packageJson.package_id}/review`,
		{ data: { expected_version: 1, action: "approve" } },
	);
	assert.equal(duplicate.status(), 409);

	const second = await page.request.post(`${base}/demos/schema`);
	const secondReport = await second.json();
	const secondPackage = await page.request.post(
		`${base}/investigations/${secondReport.investigation_id}/approval-packages`,
	);
	const original = await secondPackage.json();
	const revised = await page.request.post(
		`${base}/approval-packages/${original.package_id}/review`,
		{
			data: {
				expected_version: original.version,
				action: "request_revision",
				reviewer: "Review test",
				comments: "Please re-evaluate the evidence and preserve the prior version.",
			},
		},
	);
	assert.equal(revised.status(), 200);
	const next = (await revised.json()).package;
	assert.equal(next.version, original.version);
	assert.equal(next.review_status, "revision_requested");
	assert.equal(next.package_id, original.package_id);
	assert.match((await revised.json()).message, /additional evidence|new investigation/i);
	const history = await json(`/approval-packages/${original.package_id}/versions`);
	assert.deepEqual(history.map((item) => item.version), [1]);
	assert.equal(history[0].plan.recommendation.proposed_change, original.plan.recommendation.proposed_change);

	assert.deepEqual(errors, []);
	console.log("Passed Level 2 approval, revision, export, and replay journeys.");
} catch (error) {
	console.error(page.url(), errors);
	await page.screenshot({ path: "test-results/level2-failure.png" });
	throw error;
} finally {
	await browser.close();
}
