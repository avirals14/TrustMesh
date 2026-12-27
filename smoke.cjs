require("node:fs").mkdirSync("artifacts", { recursive: true });
const { chromium } = require("playwright-core");
(async () => {
  const browser = await chromium.launch({ channel: "msedge", headless: true });
  try {
    const page = await browser.newPage({
      viewport: { width: 1366, height: 900 },
    });
    page.setDefaultTimeout(14000);
    page.on("pageerror", console.error);
    page.on("console", (msg) => {
      if (msg.type() === "error") console.error(msg.text());
    });
    await page.goto(process.argv[2] || "http://127.0.0.1:8765/");
    await page.click('button[title="Reset session"]');
    await page.click("dialog .primary");
    await page.waitForSelector("#status.Ready");
    await page.waitForSelector(".node");
    await page.screenshot({ path: "artifacts/dashboard.png" });
    await page.click("#run");
    await page.click("#stop");
    await page.waitForSelector("#status.Stopped");
    await page.click("#run");
    await page.waitForSelector("#status.Complete");
    for (let i = 0; i < 3; i++) {
      await page.locator(".attack button").nth(i).click();
      await page.waitForSelector(".attack:nth-child(" + (i + 1) + ") .ok");
    }
    console.log(
      await page.innerText("#report"),
      await page.innerText("#count"),
    );
    await page.screenshot({ path: "artifacts/results.png", fullPage: true });
    await page.getByText("Auto-recovery", { exact: true }).click();
    await page.waitForSelector("#status.Ready");
    await page.click("#run");
    await page.waitForSelector("#status.Complete");
    await page.waitForSelector(".node:has-text('Vega')");
    await page.screenshot({ path: "artifacts/recovery.png", fullPage: true });
    await page.click("#proof");
    await page.waitForSelector("dialog .download");
    console.log(await page.innerText("#content"));
    await page.click("dialog .bar button");
    await page.click("footer button");
    await page.waitForSelector(".rank");
    await page.click("dialog .bar button");
    await page.getByText("Edge cases", { exact: true }).click();
    await page.waitForSelector("#status.Ready");
    await page.click("#run");
    await page.waitForSelector("#status.Complete");
    await page.locator("tr:has-text('Split risk')").first().click();
    console.log(await page.innerText("#content"));
    await page.click("dialog .bar button");
    await page.setViewportSize({ width: 390, height: 844 });
    console.log(
      "mobile width",
      await page.evaluate(() => document.body.scrollWidth),
    );
    await page.screenshot({ path: "artifacts/phone.png" });
    await page.click(".node");
    await page.click("dialog .bar button");
    await page.click('button[title="Reset session"]');
    await page.click("dialog .primary");
    await page.waitForSelector("#status.Ready");
  } finally {
    await browser.close();
  }
})();
