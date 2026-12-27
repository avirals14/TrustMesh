const { chromium } = require("playwright-core");
const assert = require("node:assert/strict");
const fs = require("node:fs");
fs.mkdirSync("artifacts", { recursive: true });
(async () => {
  const browser = await chromium.launch({ channel: "msedge", headless: true });
  const url = process.argv[2] || "http://127.0.0.1:8778/live/";
  const key = new URL(url).host.replaceAll(":", "-");
  try {
    const page = await browser.newPage({
      viewport: { width: 1366, height: 900 },
    });
    page.setDefaultTimeout(14000);
    const errors = [];
    page.on("pageerror", (e) => errors.push(e.message));
    page.on("dialog", async (d) => {
      errors.push(d.message());
      await d.dismiss();
    });
    const click = (sel) => page.locator(sel).first().click();
    const close = () => click("dialog .bar button");
    const image = (name) =>
      page.screenshot({ path: "artifacts/" + key + "-" + name + ".png" });
    const run = async () => {
      await click("#run");
      await page.waitForSelector("#status.Running");
      await page.waitForSelector("#status.Complete");
    };
    await page.goto(url);
    await page.waitForSelector(
      "#status.Ready, #status.Complete, #status.Stopped",
      { timeout: 90000 },
    );
    await click("[title='Reset session']");
    await click("dialog .primary");
    await page.waitForSelector("#status.Ready");
    await image("dashboard");
    await click("#registry");
    const register = async (name, role) => {
      await page.fill('[name="alias"]', name);
      await page.fill('[name="owner"]', "Test Lab");
      await page.selectOption('[name="skill"]', role);
      await click("#enroll .primary");
      await page.waitForSelector(
        '[aria-label="Availability for ' + name + '"]',
      );
    };
    await register("Bluff", "Dishonest");
    await register("Nova", "Audit");
    for (const name of ["Iris", "Vega"]) {
      const button = '[aria-label="Availability for ' + name + '"]';
      await click(button);
      await page.waitForSelector(button + "[aria-checked=false]");
    }
    await image("registry");
    await close();
    await run();
    assert.match(await page.innerText("#insight"), /Nova/);
    assert.match(await page.innerText("#insight"), /Bluff/);
    console.log("Recovered from dishonest registered agent");
    await click("#rate");
    await click(".ticket:has-text('Nova')");
    await page.waitForSelector("text=Signature verified");
    await click(".stars button:last-child");
    await page.waitForSelector("text=Signed review recorded", {
      state: "attached",
    });
    assert.match(await page.innerText("dialog"), /Peer signature verified/);
    await image("review");
    await close();
    await click("#history");
    await click(".ticket:has-text('Bluff')");
    await page.waitForSelector("text=Work rejected");
    assert.equal(await page.locator(".stars").count(), 0);
    await close();
    await click("#scenarios button:nth-child(4)");
    await page.locator("#lines fieldset input").nth(3).fill("90.00");
    await click("#batch .primary");
    await page.waitForSelector("text=3 synthetic receipts");
    await run();
    assert.match(await page.innerText("#report"), /134.50/);
    await click("tr:has-text('Split risk')");
    assert.match(await page.innerText("dialog"), /115.00/);
    await close();
    console.log("Signed reviews and custom decisions passed");
    await run();
    await run();
    await click("#history");
    await page.waitForSelector("text=Repeat credit exhausted");
    await image("ledger");
    await close();
    await page.setViewportSize({ width: 390, height: 844 });
    await page.evaluate(() => window.scrollTo(0, 0));
    await image("phone");
    assert.equal(await page.evaluate(() => document.body.scrollWidth), 390);
    for (const selector of [
      "#registry",
      "#history",
      "#scenarios button:nth-child(4)",
    ]) {
      await click(selector);
      assert.ok(
        await page
          .locator("dialog")
          .evaluate((d) => d.scrollWidth <= d.clientWidth + 1),
      );
      await close();
    }
    assert.deepEqual(errors, []);
    console.log("Repeat limits and mobile dialogs passed", url);
  } finally {
    await browser.close();
  }
})();
