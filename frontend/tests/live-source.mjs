import assert from "node:assert/strict";
import { chromium } from "playwright";

const base = process.env.NEXUS_TEST_BASE ?? "http://127.0.0.1:8019";
const browser = await chromium.launch({ channel: "chrome" });
try {
	const page = await browser.newPage();
	page.setDefaultTimeout(8000);
	await page.goto(`${base}/#/new?view=live`);
	await page.getByRole("tab", { name: "Live investigation" }).waitFor();
	await page.locator(".live-status").getByText("Connected", { exact: true }).waitFor();
	await page.getByRole("button", { name: "Start monitoring" }).click();
	await page.waitForURL(/#\/report\//);
	await page.locator(".finding").waitFor();
	const investigationId = page.url().split("/")[5];
	const reportResponse = await page.request.get(`${base}/investigations/${investigationId}`);
	assert.equal(reportResponse.status(), 200);
	const report = await reportResponse.json();
	assert.match(report.original_signal.message, /Synthetic request failure/);
	assert.equal(report.original_signal.correlation_ids.event, "demo-0001");
	const factsResponse = await page.request.get(
		`${base}/investigations/${investigationId}/evidence`,
	);
	assert.equal(factsResponse.status(), 200);
	const facts = await factsResponse.json();
	assert(facts.some((fact) => fact.ingestion === "live_monitored_file"));
	console.log(`Live UI journey passed: ${investigationId}; ${facts.length} evidence record(s).`);
} finally {
	await browser.close();
}
