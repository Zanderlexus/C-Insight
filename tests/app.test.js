// Clicks through the app like a guest without an account. Usage: node tests/app.test.js http://localhost:8770/ [folder for screenshots]
// The database is replaced by fixed answers, so the test never reads or changes real data.
process.env.TZ = "Europe/Berlin"; // dates in this file and in the browser must agree
const { chromium, devices } = require("playwright");
const BASE = process.argv[2] || "http://localhost:8770/", SHOTS = process.argv[3];
let failed = 0;
const ok = (cond, name, more = "") => { if (!cond) failed++; console.log(`${cond ? "ok  " : "FAIL"} ${name}${cond ? "" : "  " + more}`); };
const day = n => { const d = new Date(); d.setDate(d.getDate() + n); return d; };
const at = (n, h) => { const d = day(n); d.setHours(h, 0, 0, 0); return d.toISOString(); };
const checked = day(-1).toISOString().slice(0, 10);
const EVENTS = [
  { club_id: 0, title: "Test Night <b>bold</b>", starts_at: at(3, 23), price_cents: null, min_age: 20, source: "website", url: "https://www.bruecks.club/events/x", checked_on: checked, time_known: true },
  { club_id: 6, title: "Kleiner Freitag", starts_at: at(4, 22), price_cents: 500, min_age: null, source: "website", url: "https://www.kleinefreiheit.info/", checked_on: checked, time_known: false },
  { club_id: 5, title: "Team Event", starts_at: at(5, 22), price_cents: 0, min_age: 18, source: "club", url: "javascript:alert(1)", checked_on: null, time_known: true },
  { club_id: 5, title: "Mallorca Party", starts_at: at(9, 22), price_cents: null, min_age: 18, source: "website", url: "https://www.example.com/m", checked_on: checked, time_known: true },
  { club_id: 0, title: "A very long event title that needs a lot of room on a small poster", starts_at: at(12, 23), price_cents: null, min_age: null, source: "website", url: "https://www.example.com/l", checked_on: checked, time_known: true }
];
const info = { description: "A club in Osnabrück.", address: "Teststraße 1, 49074 Osnabrück", hours: "See the calendar.", entry: "Depends on the event.", music: "Mixed", highlights: ["Two areas"], contact: "test@example.com", website: "https://www.example.com/", eventsUrl: "https://www.example.com/events", researched: "5 December 2026", sources: [{ label: "Website", url: "https://www.example.com/" }] };
const CLUBS = [[0, "Brücks", "pink", 52.2685, 8.0598], [5, "Alando Palais", "cyan", 52.2712, 8.0562], [6, "Kleine Freiheit", "gold", 52.2679, 8.0588]].map(([id, name, tone, lat, lng]) => ({ id, name, tone, lat, lng, city: "Osnabrück", genre: "Party", art: "g-electronic", entry_age: 18, info }));
// words that would claim something about a real club that nobody knows
const BANNED = /demo ticket|checkout|fullness trend|busiest|sample menu|demo friend|you’re on the list|\breal offer|After Hours|5\.0 · 6/i;

async function open(browser, device, { state, events = EVENTS, moods = [], hash = "", adult = true, script } = {}) {
  const ctx = await browser.newContext({ timezoneId: "Europe/Berlin", ...device, serviceWorkers: "block", acceptDownloads: true });
  await ctx.addInitScript(([s, a]) => { if (sessionStorage.seeded) return; sessionStorage.seeded = 1; if (a) localStorage.setItem("c-insight-adult", "1"); if (s) localStorage.setItem("pulse-app-v1", JSON.stringify(s)); }, [state || null, adult]);
  if (script) await ctx.addInitScript(script);
  ctx.setDefaultTimeout(8000);
  const page = await ctx.newPage(), problems = [], foreign = new Set();
  page.on("pageerror", e => problems.push("error: " + e.message));
  page.on("console", m => m.type() === "error" && problems.push("console: " + m.text()));
  page.on("request", r => { const u = new URL(r.url()); if (/^http/.test(u.protocol) && u.origin !== new URL(BASE).origin && !/supabase\.co$/.test(u.host)) foreign.add(u.host); });
  const json = body => ({ status: 200, contentType: "application/json", headers: { "access-control-allow-origin": "*" }, body: JSON.stringify(body) });
  await page.route(/supabase\.co\/rest\/v1\//, r => {
    const u = r.request().url();
    if (r.request().method() === "OPTIONS") return r.fulfill({ status: 204, headers: { "access-control-allow-origin": "*", "access-control-allow-headers": "*", "access-control-allow-methods": "*" } });
    if (/\/events\?/.test(u)) { if (!/source=neq\.example/.test(u)) problems.push("events are not filtered"); return r.fulfill(json(events)); }
    if (/club_review_stats/.test(u)) return r.fulfill(json([{ club_id: 5, review_count: 3, avg_rating: 4.33 }]));
    if (/club_moods/.test(u)) return r.fulfill(json(moods));
    if (/\/clubs\?/.test(u)) return r.fulfill(json(CLUBS));
    return r.fulfill(json([]));
  });
  await page.goto(BASE + hash); await page.waitForTimeout(900);
  return { ctx, page, problems, foreign };
}
// innerText follows text-transform, so uppercase poster lettering is switched off while reading
const text = page => page.evaluate(() => { const css = new CSSStyleSheet(); css.replaceSync("*{text-transform:none!important}"); document.adoptedStyleSheets = [css]; const t = document.querySelector("#view").innerText; document.adoptedStyleSheets = []; return t; });

(async () => {
  const browser = await chromium.launch();
  const phone = devices["iPhone 13"], desktop = { viewport: { width: 1360, height: 900 } };

  const jobs = [];
  for (const [label, dev] of [["phone", phone], ["desktop", desktop]]) jobs.push((async () => {
    const { ctx, page, problems, foreign } = await open(browser, dev);
    for (const r of ["discover", "club-0", "club-5", "club-6", "map", "plans", "drinks", "chats", "rewards", "credits", "profile", "connect-tester", "manage", "imprint", "privacy", "terms", "tickets"]) {
      await page.evaluate(h => { location.hash = h; }, r); await page.waitForTimeout(r === "map" ? 1500 : 250);
      const t = await text(page), wide = await page.evaluate(() => document.documentElement.scrollWidth - innerWidth);
      ok(t.length > 80, `${label} ${r}: page shows`, t.slice(0, 80));
      ok(!BANNED.test(t), `${label} ${r}: no made-up claims`, (t.match(BANNED) || [])[0]);
      ok(!/undefined|NaN|\[object|null\b/.test(t), `${label} ${r}: no broken values`, (t.match(/.{30}(undefined|NaN|\[object|null).{20}/) || [])[0]);
      ok(wide <= 1, `${label} ${r}: fits the screen`, wide + "px too wide");
      if (SHOTS) await page.screenshot({ path: `${SHOTS}/${label}-${r}.png`, fullPage: r !== "map" });
    }
    ok(foreign.size === 0, `${label}: no third-party requests`, [...foreign].join());
    ok(problems.length === 0, `${label}: no errors`, problems.slice(0, 4).join(" | "));
    await ctx.close();
  })());

  jobs.push((async () => { // programme, ratings, plans, calendar file
    const { ctx, page, problems } = await open(browser, desktop);
    let t = await text(page);
    ok(/Coming up in Osnabrück/.test(t) && /Test Night <b>bold<\/b>/.test(t), "programme is listed and titles are escaped");
    ok(/last checked/.test(t), "programme names the day of the last check");
    ok(!/€0\.00/.test(t) && /€5\.00/.test(t), "only prices the club states");
    ok(/4\.3 · 3 ratings/.test(t) && /No ratings yet/.test(t), "average shows only checked ratings");
    ok(/gets 100 credits, good or bad/.test(t), "credits for ratings are disclosed next to the ratings");
    ok(await page.locator('a[href^="javascript"]').count() === 0, "unsafe links are dropped");
    await page.click('.poster h3 button >> nth=0'); ok(/Test Night <b>bold<\/b>/.test(await page.innerText("#modal")) && /Details and tickets at the club|Plan this night/.test(await page.innerText("#modal")), "tapping a poster opens the event"); await page.click('#modal [data-act="close"]');
    await page.click('[data-act="all-events"]'); ok(await page.locator("#agenda .event-row").count() > 3, "the full list of dates folds out"); await page.click('[data-act="all-events"]');
    ok(await page.evaluate(() => [...document.images].every(i => i.complete && i.naturalWidth > 0)), "all pictures load");
    await page.click('.poster [data-act="plan"] >> nth=0'); await page.waitForSelector("#plan-form");
    ok(await page.inputValue('#plan-form [name=time]') === "23:00", "plan takes the start time");
    await page.fill('#plan-form [name=note]', "Bring ID, cash; \"black\" & Ü"); await page.click("#plan-save"); await page.waitForTimeout(300);
    t = await text(page); ok(/Test Night/.test(t) && /Bring ID/.test(t) && /Your plan/i.test(t), "plan is saved");
    const [dl] = await Promise.all([page.waitForEvent("download"), page.click('[data-act="plan-ics"]')]);
    const ics = require("fs").readFileSync(await dl.path(), "utf8"), d = day(3);
    const want = `${d.getFullYear()}${String(d.getMonth() + 1).padStart(2, "0")}${String(d.getDate()).padStart(2, "0")}`;
    ok(/^BEGIN:VCALENDAR\r\n/.test(ics) && /END:VCALENDAR\r\n$/.test(ics) && /Bring ID\\, cash\\;/.test(ics.replace(/\r\n /g, "")), "calendar file is valid and escaped", ics);
    ok(new RegExp("DTSTART:" + want + "T2[12]0000Z").test(ics), "calendar time is right", (ics.match(/DTSTART.*/) || [])[0]);
    ok(ics.split("\r\n").every(l => Buffer.byteLength(l) <= 75), "calendar lines are folded");
    await page.click('[data-act="plan-edit"]'); await page.selectOption('#plan-form [name=club]', "5"); await page.click("#plan-save"); await page.waitForTimeout(300);
    t = await text(page); ok(/Alando Palais/.test(t) && !/Test Night/.test(t), "changing the club drops the old event title");
    await page.evaluate(() => { location.hash = "discover"; }); await page.waitForTimeout(200);
    ok(/Your next night/i.test(await text(page)), "next plan shows on the start page");
    await page.evaluate(() => { location.hash = "plans"; }); await page.waitForTimeout(200);
    await page.click('[data-act="plan-remove"]'); await page.click('[data-act="confirm-plan-remove"]'); await page.waitForTimeout(200);
    ok(/Nothing planned yet/.test(await text(page)), "plan can be removed");
    // drinks and tab
    await page.evaluate(() => { location.hash = "drinks"; }); await page.waitForTimeout(200);
    ok(!/€/.test(await text(page)), "no drink prices without a menu from the club");
    for (let i = 0; i < 2; i++) await page.click('[data-act="tab-add"][data-arg="beer"]');
    t = await text(page); ok(/2\s*with alcohol/.test(t) && /Leave the car/.test(t) && /Time for a glass of water/.test(t), "tab counts and reminds of water");
    await page.click('[data-act="rate-drink"][data-arg="cola"]'); await page.click('#drink-form label:has(input[value="4"])'); await page.click('#drink-form .btn:not(.ghost)'); await page.waitForTimeout(200);
    ok(/You: ★★★★☆/.test(await text(page)), "drink rating is saved");
    // rating a club needs an account
    await page.evaluate(() => { location.hash = "club-0"; }); await page.waitForTimeout(200);
    await page.click('[data-act="review"]'); ok(/Ratings need an account/.test(await page.innerText("#modal")), "rating a club asks for an account");
    await page.click('#modal [data-act="signin"]'); ok(await page.locator("#signin-email").count() === 1 && await page.locator('[data-act="signin-pw"]').count() === 0, "sign-in opens, test login is hidden");
    await page.keyboard.press("Escape");
    // settings and data
    await page.evaluate(() => { location.hash = "profile"; }); await page.waitForTimeout(200);
    await page.click('[data-act="toggle"][data-arg="calm"]'); ok(await page.evaluate(() => document.documentElement.classList.contains("calm") && getComputedStyle(document.querySelector(".switch"), "::after").transitionDuration === "0s"), "calm mode stops motion");
    const [dj] = await Promise.all([page.waitForEvent("download"), page.click('[data-act="export"]')]);
    const mine = JSON.parse(require("fs").readFileSync(await dj.path(), "utf8")); ok(mine.this_device?.drinkReviews?.["0:cola"]?.stars === 4, "data export contains my data");
    ok(await page.title() === "Profile · C-Insight", "page title follows the page", await page.title());
    ok(problems.length === 0, "flow: no errors", problems.join(" | "));
    await ctx.close();
  })());

  jobs.push((async () => { // the mood of the night comes only from ratings of guests inside
    const now = Date.now(), hour = Math.floor(now / 3600e3) * 3600e3, iso = t => new Date(t).toISOString();
    const running = [{ ...EVENTS[0], club_id: 0, starts_at: iso(hour - 2 * 3600e3) }, { ...EVENTS[1], club_id: 6, starts_at: iso(hour - 3600e3) }, EVENTS[2]];
    const moods = [{ club: 0, now: { reports: 3, level: 3.33, mood: 2.67, at: iso(now - 6e5), levels: [0, 0, 2, 1], moods: [0, 1, 2] }, hours: [{ hour: iso(hour - 3600e3), level: 2 }, { hour: iso(hour), level: 3.33 }] },
      { club: 6, now: { reports: 1, level: 4, mood: 3, at: iso(now - 3 * 3600e3) }, hours: [] }];
    const { ctx, page, problems } = await open(browser, phone, { events: running, moods });
    const row = n => page.locator(".mood-line", { hasText: n });
    ok(/Live[\s\S]*Busy · Energetic[\s\S]*Rated by 3 guests inside/i.test(await row("Brücks").innerText()), "ratings of guests show as live", await row("Brücks").innerText());
    ok(await row("Brücks").locator("i.real").count() === 2 && await row("Brücks").locator("i.now.real s.on").count() === 3, "hours with ratings are lit");
    ok(!/Live|Packed/.test(await row("Kleine Freiheit").innerText()), "an old rating is not shown as live", await row("Kleine Freiheit").innerText());
    ok(await row("Alando").locator(".glow-line, s.on").count() === 0 && !/Estimate|Peak/.test(await text(page)), "without ratings the lights stay off, nothing is predicted");
    ok(await page.locator(".mood-line .bars:not(.bulbs)").count() === 1 && await page.locator(".mood-line .wave").count() === 1 && await page.locator(".mood-line .bulbs").count() === 1, "every club has its own meter");
    ok(/^Brücks/.test(await page.locator(".mood-line").first().innerText()), "the liveliest club comes first");
    ok(/Rated by the guests who are inside right now/.test(await text(page)), "the board says where the mood comes from");
    await page.locator(".mood-line .who").first().click(); await page.waitForTimeout(250);
    ok(/The feel of the night/.test(await text(page)) && await page.locator(".meter.large .now").count() === 1, "club page has the big meter");
    ok(/What the guests inside say/.test(await text(page)) && (await page.locator(".votes td.num").allInnerTexts()).join() === "1,2,0,0,2,1,0", "club page counts the answers", (await page.locator(".votes td.num").allInnerTexts()).join());
    await page.click('[data-act="mood-open"][data-arg="0|good"]'); ok(/Mood ratings need an account/.test(await page.innerText("#modal")), "rating the mood asks for an account");
    await page.keyboard.press("Escape"); await page.evaluate(() => { location.hash = "map"; }); await page.click('.place:has-text("Brücks")'); await page.waitForTimeout(200);
    ok(/Busy/.test(await page.innerText("#map-detail")), "the map list shows the mood, even while the map is loading");
    ok(problems.length === 0, "mood: no errors", problems.join(" | "));
    await ctx.close();
  })());

  jobs.push((async () => { // someone who used the old version
    const old = { schema: 3, name: "Alex", handle: "alex.cinsight", private: true, friends: ["Mia"], favorites: [0, 3], tickets: [{ id: 1, club: 0, code: "CI-X" }], visited: [0], rewards: [{ id: "a", type: "entry", label: "Free entry", club: 0, issued: 1 }], creditLedger: [{ id: "x", delta: 100 }], chats: [{ id: "mia", name: "Mia", messages: [] }], reviewLog: [{ key: "0:2026-11-27", club: 0, night: "2026-11-27", rating: 5 }], reviewActivityDays: [], drinkReviews: {}, mood: {}, tab: { night: "", items: [] } };
    const { ctx, page, problems } = await open(browser, phone, { state: old });
    const s = await page.evaluate(() => JSON.parse(localStorage.getItem("pulse-app-v1")));
    ok(!("tickets" in s) && !("rewards" in s) && !("chats" in s) && !("private" in s) && s.name === "" && s.favorites.join() === "0", "old example data is cleaned up, favourites stay", JSON.stringify(s));
    ok(problems.length === 0, "old data: no errors", problems.join(" | "));
    await ctx.close();
  })());
  jobs.push((async () => { // no events at all, no network data
    const { ctx, page, problems } = await open(browser, phone, { events: [] });
    const t = await text(page); ok(/Pick a club and a date/.test(t) && /Usually Thursdays/.test(t) && !/Coming up in/.test(t), "works without any dates");
    ok(problems.length === 0, "empty: no errors", problems.join(" | "));
    await ctx.close();
  })());
  jobs.push((async () => { // 18+ gate and the safe-night shortcut
    const { ctx, page } = await open(browser, phone, { adult: false, hash: "#safe" });
    ok(await page.locator("#age-gate").count() === 1 && !(await page.locator("#modal[open]").count()), "18+ gate comes first");
    await page.click('[data-act="age-yes"]'); ok(await page.locator("#age-gate").count() === 0, "gate opens for adults");
    await ctx.close();
    const b = await open(browser, phone, { hash: "#safe", script: () => { navigator.share = d => { window.__shared = d; return Promise.resolve(); }; } });
    ok(/112/.test(await b.page.innerText("#modal")), "safe-night shortcut opens the help");
    await b.page.click('[data-act="home-safe"]'); await b.page.waitForTimeout(100);
    ok(/home safe/.test((await b.page.evaluate(() => window.__shared?.text)) || ""), "home safe uses the share menu");
    await b.ctx.close();
  })());
  for (const r of await Promise.allSettled(jobs)) if (r.status === "rejected") ok(false, "a test stopped", String(r.reason).slice(0, 400));
  await browser.close();
  console.log(failed ? `\n${failed} checks failed` : "\nall checks passed");
  process.exit(failed ? 1 : 0);
})();
