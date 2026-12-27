const { chromium } = require("playwright-core");
const assert = require("node:assert/strict");
(async () => {
  const browser = await chromium.launch({ channel: "msedge", headless: true });
  try {
    const context = await browser.newContext();
    const url = process.argv[2] || "http://127.0.0.1:8778/live/";
    const open = async () => {
      const page = await context.newPage();
      page.on("pageerror", (err) => console.error(err.message));
      page.on("console", (m) => {
        if (m.type() === "error") console.error(m.text().slice(0, 600));
      });
      page.on("requestfailed", (r) => console.error(r.url(), r.failure()));
      page.setDefaultTimeout(16000);
      const at = Date.now();
      await page.goto(url);
      await page.waitForSelector("#status.Ready, #retry:not([hidden])", {
        timeout: 100000,
      });
      assert.equal(await page.locator("#status").innerText(), "Ready");
      console.log("Ready", Date.now() - at);
      return page;
    };
    const p = await open();
    const q = await open();
    await p.click("#run");
    await p.click("#stop");
    await p.waitForSelector("#status.Stopped");
    await p.click("#scenarios button:nth-child(3)");
    await p.waitForSelector("#status.Ready");
    await p.click("#run");
    await p.waitForSelector("#status.Complete");
    assert.match(await p.innerText("#insight"), /Vega/);
    assert.match(await p.innerText("#report"), /569.60/);
    await p.click("#proof");
    await p.waitForSelector("dialog .download");
    assert.equal(await p.locator("dialog .rank .ok:first-child").count(), 4);
    const download = p.waitForEvent("download");
    await p.click("dialog .download");
    const records = JSON.parse(
      require("fs").readFileSync(await (await download).path()),
    );
    assert.equal(records.length, 4);
    await p.click("dialog .bar button");
    for (let i = 1; i <= 3; i++) {
      await p.click(".attack:nth-child(" + i + ") button");
      await p.waitForSelector(".attack:nth-child(" + i + ") .ok");
    }
    assert.match(await p.innerText("#count"), /3 . 3 blocked/);
    assert.equal(await q.innerText("#status"), "Ready");
    await q.click("#scenarios button:nth-child(2)");
    await q.waitForSelector("text=6 synthetic receipts");
    await q.click("#run");
    await q.waitForSelector("#status.Complete");
    assert.match(await q.innerText("#report"), /293.81/);
    await q.click('[title="Reset session"]');
    await q.click("dialog .primary");
    await q.waitForSelector("#status.Ready");
    assert.match(await p.innerText("#report"), /569.60/);
    console.log(
      "Passed recovery, stop, signatures, evidence download, attacks, edge cases and independent sessions",
    );
  } finally {
    await browser.close();
  }
})();
