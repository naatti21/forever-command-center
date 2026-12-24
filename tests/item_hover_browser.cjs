/* Item stats on hover, on keyboard focus and in the touch sheet; rested time in days and hours.
   PLAYWRIGHT_MODULE and CHROMIUM_EXECUTABLE as in the other browser tests; FCC_SHOTS=<folder> also saves pictures. */
const assert = require("node:assert/strict");
const {spawn} = require("node:child_process");
const {once} = require("node:events");
const {mkdtemp, rm, writeFile} = require("node:fs/promises");
const {join} = require("node:path");
const {tmpdir} = require("node:os");
const {createInterface} = require("node:readline");
const {chromium} = require(process.env.PLAYWRIGHT_MODULE || "playwright");

(async () => {
    const scratch = await mkdtemp(join(tmpdir(), "fcc-hover-browser-")), saved = join(scratch, "saved.lua");
    const now = Math.floor(Date.now() / 1000);
    const gear = [[5, 10399], [7, 10400], [8, 10402], [10, 10413]].map(([slot, id]) => `{slot=${slot},itemID=${id}}`).join(",");
    await writeFile(saved, `FCCDB={schemaVersion=2,characters={
        ["name:4:SoraVale"]={firstName="Sora",surname="Vale",name="Sora Vale",classFile="DRUID",className="Druid",level=26,capturedAt=${now},
            xp=9000,xpMax=20000,restedXP=9100,isResting=true,equipment={${gear}},talents={{nodeID=21,spellID=16934,rank=5}},talentStatus="ok",
            legacy={capturedAt=${now},hardcore=false,allocations={}}},
        ["name:4:UkkoTuuli"]={firstName="Ukko",surname="Tuuli",name="Ukko Tuuli",classFile="MAGE",className="Mage",level=24,capturedAt=${now - 7200},
            xp=100,xpMax=20000,restedXP=26000,isResting=true,legacy={capturedAt=${now - 7200},hardcore=false,allocations={}}}
    }}`);
    const bridge = spawn(process.env.PYTHON || "python3", ["-m", "local_bridge", "--saved-variables", saved, "--port", "0", "--database", join(scratch, "shared.db"), "--poll-interval", "0.1"]);
    bridge.stderr.pipe(process.stderr);
    const shots = process.env.FCC_SHOTS;
    let browser;
    try {
        const [line] = await Promise.race([once(createInterface({input: bridge.stdout}), "line"),
            once(bridge, "exit").then(([code]) => { throw new Error("Bridge failed: " + code); })]);
        const url = line.match(/http:\/\/127\.0\.0\.1:\d+/)[0];
        browser = await chromium.launch({executablePath: process.env.CHROMIUM_EXECUTABLE || "/usr/bin/chromium", args: ["--no-sandbox"]});
        const open = async (options, hash) => {
            const page = await (await browser.newContext({serviceWorkers: "block", deviceScaleFactor: shots ? 2 : 1, ...options})).newPage();
            page.setDefaultTimeout(8000); page.errors = [];
            page.on("pageerror", e => page.errors.push(e.message));
            await page.goto(url + "/" + hash);
            await page.locator("#view h2").first().waitFor();
            return page;
        };
        const shot = (page, name) => shots && page.screenshot({path: join(shots, name + ".png")});
        const inside = (page, box) => page.locator(box).evaluate(e => {
            const r = e.getBoundingClientRect();
            return r.left >= 0 && r.top >= 0 && r.right <= innerWidth && r.bottom <= innerHeight + 1;
        });

        // Desktop: hovering shows the stats and what would change; nothing is opened.
        const desk = await open({viewport: {width: 1280, height: 850}}, "#equipment");
        const peek = desk.locator("#item-peek");
        const upgrade = desk.locator(".next-upgrades .lib-card").first();
        await upgrade.scrollIntoViewIfNeeded();
        await upgrade.hover();
        await peek.waitFor();
        const text = await peek.innerText();
        assert.match(text, /\d+(\.\d)? points · Feral Cat/);
        assert.match(text, /\+[\d.]+ points (if it replaces|in an empty slot)/);
        assert.equal(await desk.evaluate(() => location.hash), "#equipment");
        assert(await inside(desk, "#item-peek"));
        await shot(desk, "hover-upgrade-1280");
        await desk.mouse.move(2, 2);
        await peek.waitFor({state: "hidden"});
        // A worn item, and the upgrade named inside its button, each show their own card.
        const chest = desk.locator('.doll-button[data-slot="5"]');
        await chest.scrollIntoViewIfNeeded();
        await chest.locator(".doll-name").hover();
        await peek.waitFor();
        assert.match(await peek.innerText(), /equipped/);
        await shot(desk, "hover-worn-1280");
        await chest.locator(".doll-upgrade").hover();
        await desk.waitForFunction(() => { const p = document.querySelector("#item-peek"); return !p.hidden && /if it replaces/.test(p.innerText); });
        assert.match(await peek.locator(".peek-compare li").allInnerTexts().then(a => a.join("|")), /\+[\d.]+ (Agility|Strength)/);
        await shot(desk, "hover-compare-1280");
        // Every catalogued slot card opens whole on the screen, also at the right and bottom edges.
        for (const hash of ["#items", "#dungeons/The%20Deadmines", "#research"]) {
            await desk.goto(url + "/" + hash);
            await desk.locator('#view a[href^="#items/"]:visible').first().waitFor();
            const links = desk.locator('#view a[href^="#items/"]:visible'), count = await links.count();
            for (const i of [0, Math.min(2, count - 1), count - 1]) {
                await desk.mouse.move(2, 2);
                await links.nth(i).scrollIntoViewIfNeeded();
                await links.nth(i).hover();
                await peek.waitFor();
                assert(await inside(desk, "#item-peek"), hash + " " + i);
            }
        }
        // Keyboard focus shows it too; Escape hides it; a click still opens the item.
        await desk.goto(url + "/#items");
        await desk.locator(".lib-card").first().waitFor();
        await desk.locator(".lib-card").first().focus();
        await desk.keyboard.press("Tab");
        await peek.waitFor();
        await desk.keyboard.press("Escape");
        await peek.waitFor({state: "hidden"});
        await desk.locator(".lib-card").first().click();
        await desk.waitForFunction(() => /^#items\/\d+$/.test(location.hash));
        assert(await peek.isHidden());

        // Rested in days and hours. 20000 XP level: 20900 XP to a full pool at 125 XP an hour = 168 hours = 7 d.
        await desk.goto(url + "/#roster");
        await desk.locator(".alt-table").waitFor();
        const rested = await desk.locator(".alt-rest").allInnerTexts();
        assert(rested.some(t => /Full in (6 d 2\d h|7 d)/.test(t)), rested.join("|"));
        assert(rested.some(t => /Full in 1 d [67] h/.test(t)), rested.join("|"));
        assert.match(await desk.locator(".play-next").innerText(), /full in 1 d [67] h/);
        await shot(desk, "rested-roster-1280");
        assert.deepEqual(desk.errors, []);

        // Phone: a tap opens a sheet on the same page, "All details" goes on to the item.
        for (const width of [360, 390]) {
            const phone = await open({viewport: {width, height: 800}, hasTouch: true, isMobile: true}, "#equipment");
            const sheet = phone.locator(".item-sheet");
            await phone.locator(".next-upgrades .lib-card").first().tap();
            await sheet.waitFor();
            assert.equal(await phone.evaluate(() => location.hash), "#equipment");
            assert.match(await sheet.innerText(), /points (if it replaces|in an empty slot)/);
            assert(await inside(phone, ".item-sheet"));
            assert(await phone.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
            await shot(phone, "sheet-" + width);
            await sheet.getByRole("button", {name: "Close"}).tap();
            await sheet.waitFor({state: "hidden"});
            await phone.locator('.doll-button[data-slot="5"] .doll-name').tap();
            await sheet.getByRole("button", {name: "All details"}).tap();
            await sheet.waitFor({state: "hidden"});
            assert.equal(await phone.locator('.doll-button[data-slot="5"]').getAttribute("aria-pressed"), "true");
            await phone.locator(".next-upgrades .lib-card").first().tap();
            await sheet.getByRole("button", {name: "All details"}).tap();
            await phone.waitForFunction(() => /^#items\/\d+$/.test(location.hash));
            await phone.goto(url + "/#roster");
            await phone.locator(".alt-table").waitFor();
            assert(await phone.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
            await phone.locator(".alt-table").scrollIntoViewIfNeeded();
            await shot(phone, "rested-roster-" + width);
            await phone.goto(url + "/#command");
            await phone.getByText(/Highest rested of your characters · full in 1 d/).first().waitFor();
            await shot(phone, "rested-briefing-" + width);
            assert.deepEqual(phone.errors, []);
        }
        console.log("item hover browser checks passed");
    } finally {
        await browser?.close();
        bridge.kill();
        await rm(scratch, {recursive: true, force: true});
    }
})().catch(error => { console.error(error); process.exitCode = 1; });
