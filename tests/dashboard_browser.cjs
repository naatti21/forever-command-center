/* Optional real-browser smoke test:
 * CHROMIUM_EXECUTABLE=/path/to/chromium node tests/dashboard_browser.cjs
 * Requires Playwright (PLAYWRIGHT_MODULE can point to an existing installation).
 */
const assert = require("node:assert/strict");
const {spawn} = require("node:child_process");
const {mkdtemp, rm, writeFile} = require("node:fs/promises");
const {tmpdir} = require("node:os");
const {join} = require("node:path");
const {createInterface} = require("node:readline");
const {chromium} = require(process.env.PLAYWRIGHT_MODULE || "playwright");

const fixture = `FCCDB = {
  schemaVersion = 2,
  characters = {
    ["name:5:FeralDruid"] = {
      firstName = "Feral", surname = "Druid", name = "Feral Druid",
      level = 26, restedXP = 0, isResting = true, capturedAt = 1700000000,
      professions = {{name = "<img src=x onerror=alert(1)>", rank = 42, maxRank = 75}},
    },
    ["name:3:AltMage"] = {
      firstName = "Alt", surname = "Mage", name = "Alt Mage",
      level = 14, capturedAt = 1700000100, lastKnownProfessionsAt = 1700000000,
      lastKnownProfessions = {{name = "Tailoring", rank = 15, maxRank = 75}},
    },
  },
}`;

async function main() {
  const temp = await mkdtemp(join(tmpdir(), "fcc-dashboard-test-"));
  const file = join(temp, "ForeverCommandCenter.lua");
  const server = spawn(process.env.PYTHON || "python",
    ["-m", "local_bridge", "--saved-variables", file, "--port", "0", "--poll-interval", "0.05", "--database", join(temp,"shared.db")],
    {cwd: join(__dirname, ".."), stdio: ["ignore", "pipe", "inherit"]});
  let browser;
  try {
    let url;
    const stdout = createInterface({input: server.stdout});
    for await (const line of stdout) {
      const match = line.match(/http:\/\/127\.0\.0\.1:\d+/);
      if (match) { url = match[0]; break; }
    }
    assert.ok(url, "Expected the production CLI to announce its loopback URL");
    browser = await chromium.launch({executablePath: process.env.CHROMIUM_EXECUTABLE});
    const page = await browser.newPage({viewport: {width: 320, height: 800}});
    const errors = [];
    page.on("pageerror", error => errors.push(error.message));
    await page.goto(url+"/legacy-roster");
    await page.getByText("No saved game data yet.", {exact: false}).waitFor();
    await writeFile(file, fixture);
    await page.getByRole("heading", {name: "Feral Druid"}).waitFor();
    const feral = page.locator(".card").filter({has: page.getByRole("heading", {name: "Feral Druid"})});
    const mage = page.locator(".card").filter({has: page.getByRole("heading", {name: "Alt Mage"})});
    assert.equal(await feral.locator(".xp").textContent(), "0");
    assert.equal(await mage.locator(".xp").textContent(), "Unknown");
    assert.match(await mage.locator(".stale").textContent(), /Last known/);
    assert.match(await mage.locator(".professions").textContent(), /Tailoring · 15 \/ 75/);
    assert.match(await feral.locator(".professions").textContent(), /<img src=x onerror=alert\(1\)>/);
    assert.equal(await feral.locator("img").count(), 0);
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true);
    await writeFile(file, "FCCDB = {");
    await page.getByText("Showing the last valid data.", {exact: false}).waitFor();
    assert.equal(await page.locator(".card").count(), 2);
    await writeFile(file, fixture.replace("level = 26", "level = 27"));
    await feral.getByText("Level 27", {exact: true}).waitFor();
    assert.deepEqual(errors, []);
    console.log("FCC dashboard browser smoke: blank state, live recovery, rested zero vs unknown, stale professions, text safety, 320px layout.");
  } finally {
    await browser?.close();
    if (server.exitCode === null && server.signalCode === null) {
      server.kill();
      await new Promise(resolve => server.once("exit", resolve));
    }
    await rm(temp, {recursive: true, force: true});
  }
}

main().catch(error => { console.error(error); process.exitCode = 1; });
