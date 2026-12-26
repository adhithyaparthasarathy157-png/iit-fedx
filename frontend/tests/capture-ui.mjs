import { mkdir } from "node:fs/promises";
import { chromium } from "playwright";

const base = process.env.NEXUS_TEST_URL || "http://127.0.0.1:8059";
const output = "../output/playwright";
await mkdir(output, { recursive: true });
const browser = await chromium.launch({ channel: "chrome" });
try {
	const api = await browser.newPage();
	let id = process.env.NEXUS_TEST_INVESTIGATION_ID;
	if (!id) {
		const created = await api.request.post(`${base}/demos/schema`);
		if (!created.ok()) throw new Error(`Schema demo returned ${created.status()}`);
		id = (await created.json()).investigation_id;
	}
	const page = await browser.newPage({
		viewport: { width: 1440, height: 900 },
		deviceScaleFactor: 1,
		reducedMotion: "reduce",
	});
	const capture = async (name, url) => {
		await page.goto(`${base}${url}`, { waitUntil: "networkidle" });
		if (url.includes("/report/")) {
			await page.locator(".summary").waitFor();
			if (url.includes("/workflow")) await page.locator(".workflow-phases").waitFor();
			if (url.includes("/evidence")) await page.locator(".flush tbody tr").first().waitFor();
			if (url.includes("/timeline")) await page.locator(".event").first().waitFor();
			if (url.includes("/dependencies")) {
				await page.waitForFunction(() =>
					document.querySelector(".graph .react-flow__node") ||
					document.body.innerText.includes("No dependency edges recorded"),
				);
			}
		} else if (url.endsWith("/")) {
			await page.getByRole("heading", { name: "Dashboard" }).waitFor();
		}
		await page.waitForTimeout(250);
		await page.screenshot({ path: `${output}/${name}.png`, fullPage: true });
	};
	await capture("ui-dashboard", "/#/");
	await capture("ui-new-investigation", "/#/new");
	for (const section of [
		"overview",
		"workflow",
		"evidence",
		"timeline",
		"dependencies",
		"hypotheses",
		"trace",
	]) {
		await capture(`ui-${section}`, `/#/report/${id}/${section}`);
	}
	await page.goto(`${base}/#/report/${id}/overview`, { waitUntil: "networkidle" });
	await page.locator(".causal-disclosure summary").click();
	await page.screenshot({ path: `${output}/ui-causal-chain.png`, fullPage: true });
	await page.goto(`${base}/#/report/${id}/evidence`, { waitUntil: "networkidle" });
	await page.getByRole("button", { name: "Evidence 01" }).click();
	await page.getByRole("dialog").waitFor();
	await page.screenshot({ path: `${output}/ui-evidence-detail.png`, fullPage: true });
	const packagesResponse = await page.request.get(`${base}/approval-packages?investigation_id=${id}`);
	if (!packagesResponse.ok()) throw new Error(`Approval package lookup returned ${packagesResponse.status()}`);
	if ((await packagesResponse.json()).length === 0) {
		const prepared = await page.request.post(`${base}/investigations/${id}/approval-packages`, { data: {} });
		if (!prepared.ok()) throw new Error(`Approval package preparation returned ${prepared.status()}`);
	}
	await capture("ui-approval", `/#/report/${id}/remediation`);
	await page.reload({ waitUntil: "networkidle" });
	await page.getByRole("tab", { name: "Approval package" }).click();
	await page.getByRole("heading", { name: /Approval package/ }).waitFor();
	await page.waitForTimeout(200);
	await page.screenshot({ path: `${output}/ui-approval-document.png`, fullPage: true });
	await page.setViewportSize({ width: 390, height: 844 });
	await page.goto(`${base}/#/report/${id}/overview`, { waitUntil: "networkidle" });
	await page.locator(".tabs").waitFor();
	await page.waitForTimeout(250);
	await page.screenshot({ path: `${output}/ui-mobile-overview.png`, fullPage: true });
	for (const [width, height] of [[1920, 1080], [1440, 900], [1366, 768], [1280, 720], [768, 1024], [390, 844]]) {
		await page.setViewportSize({ width, height });
		await page.goto(`${base}/#/report/${id}/overview`, { waitUntil: "networkidle" });
		await page.locator(".tabs").waitFor();
		const overflow = await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth);
		if (overflow) throw new Error(`Horizontal overflow at ${width}x${height}`);
		await page.screenshot({ path: `${output}/ui-overview-${width}x${height}.png`, fullPage: true });
	}
	console.log(`Captured dashboard, investigation screens, approval, and mobile overview for ${id}`);
} finally {
	await browser.close();
}
