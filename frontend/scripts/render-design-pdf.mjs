import { chromium } from "playwright";
import { fileURLToPath } from "node:url";

const html = new URL("../../docs/submission/design-document.html", import.meta.url);
const pdf = fileURLToPath(new URL("../../docs/submission/design-document.pdf", import.meta.url));
const browser = await chromium.launch({ channel: "chrome" });
try {
	const page = await browser.newPage();
	await page.goto(html.href, { waitUntil: "load" });
	await page.pdf({
		path: pdf,
		format: "A4",
		printBackground: true,
		margin: { top: "0", right: "0", bottom: "0", left: "0" },
	});
} finally {
	await browser.close();
}
