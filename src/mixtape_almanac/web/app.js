// The webpage: opens a file, lets the person check the months, shows the report.
// All the thinking happens in the Python package, which runs here through Pyodide.
const PYODIDE = "https://cdn.jsdelivr.net/npm/pyodide@314.0.8/";
const REMEMBER = "mixtape-almanac-setup";
const { render, save, h, count, MONTHS } = window.Almanac;
const $ = (id) => document.getElementById(id);

let session, opened, setup, sample = false, showOthers = false;
let changed = new Set(); // playlists the person edited; only these are remembered

// --- Python -----------------------------------------------------------------
let starting;
function python() {
  starting ??= (async () => {
    const { loadPyodide } = await import(`${PYODIDE}pyodide.mjs`);
    const [py, code] = await Promise.all([
      loadPyodide({ indexURL: PYODIDE }),
      fetch("mixtape_almanac.zip").then((r) => { if (!r.ok) throw new Error("missing package"); return r.arrayBuffer(); }),
    ]);
    py.unpackArchive(code, "zip");
    session = py.pyimport("mixtape_almanac.bridge").Session();
    return py;
  })();
  starting.catch(() => { starting = undefined; });
  return starting;
}
function call(name, ...args) {
  const result = JSON.parse(session.run(name, ...args));
  if (result.error) throw new Problem(result.error);
  return result.ok;
}
class Problem extends Error {}

// --- start ------------------------------------------------------------------
function status(text, bad) {
  $("status").textContent = text;
  $("status").classList.toggle("error", !!bad);
}
async function open(work) {
  $("choose").disabled = $("sample").disabled = true;
  status("Getting ready. This takes a few seconds the first time.");
  try {
    let py;
    try { py = await python(); } catch (e) { console.error(e); throw new Problem("Could not load Python. Check your connection, turn off script blockers for this page, and try again."); }
    status("Reading your playlists.");
    await new Promise((r) => setTimeout(r, 30));
    opened = work(py);
    setup = opened.setup;
    status("");
    showReview();
  } catch (e) {
    if (!(e instanceof Problem)) console.error(e);
    status(e instanceof Problem ? e.message : "Something went wrong while reading that file. Check that it is the .zip Spotify sent you.", true);
  } finally {
    $("choose").disabled = $("sample").disabled = false;
  }
}
async function openFiles(list) {
  const files = {};
  let saved = null;
  for (const f of list) {
    const bytes = new Uint8Array(await f.arrayBuffer());
    if (f.name.toLowerCase().endsWith(".json")) {
      try {
        const j = JSON.parse(new TextDecoder().decode(bytes));
        if (j.playlists && !Array.isArray(j.playlists)) { saved = j; continue; }
      } catch { /* the Python side reports unreadable files */ }
    }
    files[f.webkitRelativePath || f.name] = bytes;
  }
  if (!Object.keys(files).length) return status(saved ? "Those are saved choices. Drop them together with your Spotify data." : "No file found there.", true);
  if (!saved) try { saved = JSON.parse(localStorage.getItem(REMEMBER)); } catch { /* storage is off or empty */ }
  changed = new Set(Object.keys(saved?.playlists || {}));
  sample = false;
  open((py) => { const d = py.toPy(files); try { return call("open", d, saved ? JSON.stringify(saved) : ""); } finally { d.destroy(); } });
}
$("choose").onclick = () => $("file").click();
$("file").onchange = (e) => { openFiles([...e.target.files]); e.target.value = ""; };
$("sample").onclick = () => { sample = true; changed = new Set(); open(() => call("open_sample")); };
for (const type of ["dragenter", "dragover"]) addEventListener(type, (e) => { e.preventDefault(); $("drop").classList.add("over"); });
for (const type of ["dragleave", "drop"]) addEventListener(type, (e) => { e.preventDefault(); if (type === "drop" || !e.relatedTarget) $("drop").classList.remove("over"); });
addEventListener("drop", (e) => { if (!$("start").hidden && e.dataTransfer.files.length) openFiles([...e.dataTransfer.files]); });

// --- review -----------------------------------------------------------------
function show(id) {
  for (const x of ["start", "review", "report"]) $(x).hidden = x !== id;
  $("report-actions").hidden = id !== "report";
  if (id !== "report") document.querySelectorAll(".trace, .tip, .sheet, .tour").forEach((x) => x.remove());
  scrollTo({ top: 0, behavior: "instant" });
}
function showReview() {
  $("sotm").value = setup.sotm;
  $("hemisphere").value = setup.hemisphere;
  $("gaps").value = setup.gaps_break_streaks ? "1" : "";
  showOthers = false;
  drawRows();
  const used = inUse().length;
  $("review-title").textContent = used ? `Found ${count(used, "monthly playlist")}` : "No monthly playlists found";
  $("review-intro").textContent = used
    ? "Check the months and the songs of the month, then make your almanac. Change anything that looks wrong."
    : "None of your playlist names look like months. Tick the ones that are, and set a month for each.";
  show("review");
  $("review-title").focus({ preventScroll: true });
}
const row = (id) => setup.playlists[id];
const inUse = () => opened.playlists.filter((p) => row(p.id).use);
function touch(id) { changed.add(id); remember(); }

let order = [];
function drawRows() {
  // Matched playlists by month, then suggestions, then (on request) the rest. Rows keep their place while being edited.
  const rank = (p) => (row(p.id).use ? 0 : row(p.id).month || row(p.id).note ? 1 : 2);
  const sorted = opened.playlists.map((p) => ({ p, r: rank(p) })).sort((a, b) => a.r - b.r || (row(a.p.id).month || "").localeCompare(row(b.p.id).month || "") || a.p.name.localeCompare(b.p.name));
  const rest = sorted.filter((x) => x.r === 2), any = rest.length < sorted.length;
  order = sorted.filter((x) => x.r < 2 || showOthers || !any).map((x) => x.p);
  $("rows").replaceChildren(...order.map(drawRow));
  $("others").hidden = !rest.length || showOthers || !any;
  $("others").textContent = `Show ${count(rest.length, "other playlist")}`;
  check();
}
function drawRow(p) {
  const r = row(p.id);
  const [year, month] = (r.month || "-").split("-");
  const use = h("input", { type: "checkbox", "aria-label": `Use ${p.name}` });
  use.checked = r.use;
  const m = h("select", { "aria-label": `Month for ${p.name}` }, h("option", { value: "" }, "Month"), MONTHS.map((n, i) => h("option", { value: String(i + 1).padStart(2, "0") }, n)));
  m.value = month || "";
  const y = h("input", { type: "number", min: 1950, max: 2100, placeholder: "Year", "aria-label": `Year for ${p.name}`, value: year || "" });
  const song = h("select", { cls: "which", "aria-label": `Song of the month for ${p.name}` });
  const label = (i) => (p.tracks[i] ? `${p.tracks[i][0]}, ${p.tracks[i][1]}` : "None");
  const rule = () => ({ first: 0, last: p.tracks.length - 1 })[setup.sotm] ?? -1;
  const own = () => (r.sotm && typeof r.sotm === "object" ? r.sotm : null); // a song entered by hand
  let full = false;
  const LINK = "Paste a Spotify link", TYPED = "Type a song that\u2019s not on Spotify";
  const now = () => (own() ? ("link" in own() ? "link" : "typed") : r.sotm ?? rule());
  const text = () => ({ link: LINK, typed: TYPED })[now()] ?? (setup.sotm === "pick" && now() < 0 ? "Choose a song" : label(now()));
  const brief = () => { full = false; song.replaceChildren(h("option", { value: now() }, text())); };
  const fill = () => { // long playlists: list the songs only once someone opens the menu
    if (full) return;
    full = true;
    song.replaceChildren(h("option", { value: -1 }, "None"),
      h("optgroup", { label: "In this playlist" }, p.tracks.map((_, i) => h("option", { value: i }, label(i)))),
      h("optgroup", { label: "Another song" }, h("option", { value: "link" }, LINK), h("option", { value: "typed" }, TYPED)));
    song.value = now();
  };
  brief();
  song.addEventListener("pointerdown", fill);
  song.addEventListener("focus", fill);
  song.onchange = () => {
    const v = song.value;
    if (v === "link") r.sotm = { link: "", title: "", artist: "" };
    else if (v === "typed") r.sotm = { title: "", artist: "" };
    else if (+v === rule()) delete r.sotm;
    else r.sotm = +v;
    touch(p.id); drawOwn(); check();
    form.querySelector("input:not([hidden])")?.focus();
  };

  // The boxes for a song entered by hand
  const box = (key, name) => h("input", { type: "text", placeholder: name, "aria-label": `${name}, song of the month for ${p.name}`,
    oninput: (e) => { own()[key] = e.target.value; touch(p.id); if (key === "link") readLink(true); check(); } });
  const boxes = { link: box("link", "Spotify link"), title: box("title", "Song title"), artist: box("artist", "Artist") };
  const hint = h("span", { cls: "note", role: "status" });
  const form = h("div", { cls: "own" }, boxes.link, hint, boxes.title, boxes.artist);
  function readLink(typing) {
    // The link has no title in it, so look for the song in the person's playlists and ask only if it isn't there.
    const o = own();
    let ask = false, bad = false, text = "";
    if (o.link.trim()) {
      try {
        const known = call("lookup", o.link);
        if (known.title) { o.title = known.title; o.artist = known.artist; text = `${known.title}, ${known.artist}`; }
        else { if (typing && form.dataset.known) o.title = o.artist = ""; ask = true; text = "This song isn\u2019t in any of your playlists, so add its title and artist."; }
        form.dataset.known = known.title ? "1" : "";
      } catch (e) { bad = true; text = e.message; }
    }
    o.unread = bad || undefined;
    hint.textContent = text;
    hint.classList.toggle("bad", bad);
    boxes.title.hidden = boxes.artist.hidden = !ask;
    boxes.title.value = o.title; boxes.artist.value = o.artist;
  }
  function drawOwn() {
    const o = own();
    form.hidden = !o;
    if (!o) return;
    const linked = "link" in o;
    boxes.link.hidden = hint.hidden = !linked;
    boxes.title.hidden = boxes.artist.hidden = linked;
    for (const k of Object.keys(boxes)) boxes[k].value = o[k] ?? "";
    if (linked) readLink(false);
  }
  drawOwn();
  const when = () => {
    r.month = m.value && /^\d{4}$/.test(y.value) ? `${y.value}-${m.value}` : null;
    if (r.month && !r.use) use.checked = r.use = true;
    r.note = "";
    touch(p.id); check();
  };
  m.onchange = when; y.oninput = when;
  use.onchange = () => { r.use = use.checked; r.note = ""; touch(p.id); check(); };
  const tr = h("tr", { "data-id": p.id }, h("td", {}, use), h("td", { cls: "name" }, p.name, h("span", { cls: "note" })), h("td", { cls: "when" }, m, " ", y), h("td", { cls: "pick" }, song, form));
  tr.brief = brief;
  return tr;
}
function check() {
  // Point out what still needs fixing, next to the playlist it is about.
  const months = {};
  for (const p of inUse()) if (row(p.id).month) (months[row(p.id).month] ??= []).push(p.name);
  let bad = 0;
  for (const tr of $("rows").children) {
    const p = opened.playlists.find((x) => x.id === tr.dataset.id), r = row(p.id), note = tr.querySelector(".note");
    let text = r.note || "", wrong = true;
    const o = setup.sotm !== "none" && r.sotm && typeof r.sotm === "object" ? r.sotm : null;
    if (r.use && !p.tracks.length && !o) text = "This playlist is empty";
    else if (r.use && !r.month) text = "Needs a month and a year";
    else if (r.use && months[r.month].length > 1) text = `Same month as \u201c${months[r.month].find((n) => n !== p.name) ?? p.name}\u201d. Keep one.`;
    else if (r.use && o && "link" in o && (!o.link.trim() || o.unread)) text = "Song of the month needs a Spotify song link";
    else if (r.use && o && !(o.title.trim() && o.artist.trim())) text = "Song of the month needs a title and an artist";
    else wrong = false;
    bad += wrong;
    note.textContent = `${count(p.tracks.length, "song")}${text ? `. ${text}` : ""}`;
    note.classList.toggle("bad", wrong);
    tr.classList.toggle("off", !r.use);
    tr.querySelector(".pick").style.visibility = r.use && setup.sotm !== "none" ? "" : "hidden";
  }
  $("song-head").style.visibility = setup.sotm === "none" ? "hidden" : "";
  $("make").disabled = bad > 0 || !inUse().length;
  $("problem").textContent = bad ? `${count(bad, "playlist needs", "playlists need")} fixing.` : "";
  return !bad;
}
$("others").onclick = () => { showOthers = true; drawRows(); };
$("sotm").onchange = (e) => { setup.sotm = e.target.value; for (const tr of $("rows").children) tr.brief(); check(); remember(); };
$("gaps").onchange = (e) => { setup.gaps_break_streaks = !!e.target.value; remember(); };
$("hemisphere").onchange = (e) => { setup.hemisphere = e.target.value; remember(); };
$("restart").onclick = () => show("start");

function choices() {
  const { playlists, ...rules } = setup, kept = {};
  for (const id of changed) if (playlists[id]) { const { note, ...r } = playlists[id]; kept[id] = r; }
  return { ...rules, playlists: kept };
}
function remember() {
  if (sample) return;
  try { localStorage.setItem(REMEMBER, JSON.stringify(choices())); } catch { /* storage is off: nothing is remembered */ }
}
$("save-setup").onclick = () => save("almanac-choices.json", JSON.stringify(choices(), null, 2), "application/json");

// --- report -----------------------------------------------------------------
$("make").onclick = () => {
  try {
    const stats = call("compute", JSON.stringify(setup));
    show("report"); // first, so charts can measure themselves
    render(stats, $("report"), detailsPanel(stats));
  } catch (e) {
    if (!(e instanceof Problem)) console.error(e);
    $("problem").textContent = e instanceof Problem ? e.message : "Something went wrong. Check the months above and try again.";
  }
};
// --- release dates and genres -------------------------------------------------
// Spotify's file has neither. If the person asks, look them up on MusicBrainz, one request a second.
let run = 0; // starting another lookup, or leaving the report, ends the current one
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
function detailsPanel(stats, note = "") {
  if (!stats.sotm) return null;
  const missing = call("details_start", JSON.stringify(setup)).total;
  if (!missing) return null;
  const again = !!setup.details, message = h("p", { cls: "status", role: "status" }, note);
  const go = h("button", { cls: "button main", onclick: () => lookUp(go, stop, message) }, again ? "Try the missing ones again" : "Look them up");
  const stop = h("button", { cls: "button", hidden: true, onclick: () => { run++; finish("Stopped. What was found so far is included."); } }, "Stop");
  const minutes = Math.max(1, Math.round(missing * 2.2 / 60));
  return h("section", { cls: "block ask" },
    h("h2", {}, again ? `${count(missing, "song")} of the month not found yet` : "Add genres and release dates"),
    h("p", {}, again ? "MusicBrainz, an open music database, had no match for these. Newer and lesser-known songs may be added later."
      : "See the most common genre of each month\u2019s winners, your oldest song of the month, and which ones won the month they came out. Spotify doesn\u2019t provide genres, so this looks them up on MusicBrainz, an open music database."),
    h("p", { cls: "soft" }, `Only the titles and artists of ${again ? "these songs" : `your ${count(missing, "winning song")}`} are sent. It takes about ${count(minutes, "minute")}.`),
    h("div", { cls: "row" }, go, stop), message);
}
function finish(note) {
  if ($("report").hidden) return;
  const stats = call("compute", JSON.stringify(setup)), y = scrollY;
  render(stats, $("report"), detailsPanel(stats, note));
  scrollTo({ top: y, behavior: "instant" });
}
async function ask(url) {
  for (let attempt = 1; attempt <= 4; attempt++) {
    try {
      const r = await fetch(url, { headers: { Accept: "application/json" } });
      if (r.ok) return await r.text();
      if (r.status !== 503) return ""; // 503 means "slow down"
    } catch { return ""; }
    await wait(3000 * attempt);
  }
  return "";
}
async function lookUp(go, stop, message) {
  const me = ++run;
  go.disabled = true; stop.hidden = false;
  try {
    let step = call("details_start", JSON.stringify(setup)), failures = 0;
    while (step.url) {
      message.textContent = `Looking up ${step.done + 1} of ${step.total}.`;
      const text = await ask(step.url);
      if (me !== run) return;
      failures = text ? 0 : failures + 1;
      if (failures === 3) return finish("MusicBrainz isn\u2019t answering. Check your connection and try again in a few minutes.");
      step = call("details_next", text);
      if (step.details) { setup.details = step.details; remember(); }
      if (step.url) await wait(1100);
      if (me !== run) return;
    }
    finish("");
  } catch (e) { console.error(e); finish("Something went wrong during the lookup. What was found so far is included."); }
}
$("edit").onclick = () => { run++; drawRows(); show("review"); };
$("download").onclick = () => save("mixtape-almanac.html", call("report", JSON.stringify(setup)), "text/html");
