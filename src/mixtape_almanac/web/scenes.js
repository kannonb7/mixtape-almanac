// The themed sections, the tap-through intro and the share cards.
// report.js calls Almanac.scenes with its helpers and places what comes back.
(function () {
  "use strict";
  const { h, count, MONTHS, save } = window.Almanac;
  const FILL = { winter: "#2467d1", spring: "#00a489", summer: "#f0a000", autumn: "#d4402f" };
  const TEXT = { winter: "#fff", spring: "#1c1029", summer: "#1c1029", autumn: "#fff" };
  const PALE = { winter: "#a8c4ee", spring: "#8fd6c8", summer: "#f8d58a", autumn: "#eeaba3" };
  const FONTS = ["800 expanded 90px Archivo", "700 condensed 30px Archivo", "500 30px Archivo", '900 60px "Playfair Display"'];
  const still = () => matchMedia("(prefers-reduced-motion: reduce)").matches;
  const wait = (ms) => new Promise((r) => setTimeout(r, ms));
  const number = (ym) => +ym.slice(0, 4) * 12 + +ym.slice(5) - 1;
  const quoted = (t) => `\u201c${t}\u201d`;
  const initials = (name) => { const w = name.split(/\s+/).filter((x) => /[\p{L}\p{N}]/u.test(x)); return (w.length > 1 ? [w[0], w[w.length - 1]].map((x) => [...x.replace(/^[^\p{L}\p{N}]+/u, "")][0]).join("") : [...name].slice(0, 2).join("")).toUpperCase(); };
  let toured = false; // the intro opens by itself once per visit

  window.Almanac.scenes = function (c) {
    const { d, S, M, People, so, sum, at, short, span, pct, trace, openArtist, say, quiet, block, group, line, artistOf, root } = c;
    const last = M.length - 1, years = d.years.map((y) => y.year);

    // --- newspaper ------------------------------------------------------------
    // Every event worth a headline, with the month it happened in and how newsworthy it is.
    const events = [];
    const news = (kind, i, weight, who, head, body, open) => events.push({ kind, i, weight, who, head, body, open });
    for (const [a, p] of Object.entries(People)) {
      const x = p.gap;
      if (!x || x.away < 6 || p.months.length < 3) continue;
      const song = p.songs.find((k) => S[k].months.includes(x.back));
      news("artist", x.back, x.away + p.months.length * 0.3, a, `${p.artist} returns after ${x.away} months away`,
        `Last seen in ${at(x.left)}, ${p.artist} came back in ${at(x.back)} with ${quoted(S[song].title)}. No explanation was given.`, () => openArtist(a));
    }
    for (const [k, s] of Object.entries(S)) {
      const a = artistOf(k), open = () => trace(k);
      if (s.wins.length) {
        const delay = number(M[s.wins[0]].month) - number(M[s.months[0]].month);
        if (delay > 2) news("wait", s.wins[0], delay * 1.1, a, `${quoted(s.title)} wins after a ${delay}-month wait`, `First heard in ${at(s.months[0])}, the song by ${s.artist} was finally named song of the month in ${at(s.wins[0])}.`, open);
        if (s.wins.length > 1) news("again", s.wins[1], 14, a, `${quoted(s.title)} does it again`, `One win was not enough for ${s.artist}, whose song was named song of the month in both ${at(s.wins[0])} and ${at(s.wins[1])}.`, open);
      }
      if (s.comeback && s.comeback.away > 5) news("song", s.comeback.back, s.comeback.away * 0.6, a, `${quoted(s.title)} resurfaces after ${s.comeback.away} months`, `Many had given up on it after ${at(s.comeback.left)}, but the song by ${s.artist} reappeared in ${at(s.comeback.back)}.`, open);
      if (s.streak.length > 2) news("streak", s.streak.end, s.streak.length * 3, a, `${quoted(s.title)} refuses to leave`, `The song by ${s.artist} held its place for ${s.streak.length} playlists in a row, from ${at(s.streak.start)} to ${at(s.streak.end)}.`, open);
    }
    M.forEach((m, i) => {
      if (m.main_count < 4 || m.main_count / m.size < 0.3) return;
      const name = People[m.main_artist] ? People[m.main_artist].artist : "One artist", rest = m.size - m.main_count;
      news("takeover", i, m.main_count / m.size * 32, m.main_artist, `${name} takes over ${at(i)}`, `${m.main_count} of the month\u2019s ${m.size} songs came from one artist. ${rest ? `The other ${rest} had to make do.` : "Nobody else got a look in."}`, () => openArtist(m.main_artist));
    });
    const quietNews = (y) => { // for years when little happened, and to fill the page
      const inside = y ? y.at : M.map((_, i) => i), extra = [];
      const fresh = inside.filter((i) => i > 0).reduce((b, i) => (b === null || M[i].new_artists > M[b].new_artists ? i : b), null);
      if (fresh !== null && M[fresh].new_artists > 2) extra.push({ i: fresh, weight: 9, who: "", head: `${M[fresh].new_artists} newcomers arrive at once`, body: `${at(fresh)} introduced more unfamiliar artists than any other month${y ? ` of ${y.year}` : " since the first"}.` });
      if (y) extra.push({ i: y.at[0], weight: 1, who: "", head: `${y.discovered} new songs enter circulation`, body: `They were among ${count(y.songs, "song")} played across ${count(y.months, "playlist")} in ${y.year}.` });
      else extra.push({ i: last, weight: 8, who: "", head: `${pct(sum.one_month_songs / sum.songs)} of songs never return, study finds`, body: `Of ${count(sum.songs, "song")} examined, ${sum.one_month_songs.toLocaleString("en-US")} appeared in a single month and were not heard from again.` });
      const b = !y && so && d.artist_records.bridesmaids[0];
      if (b) extra.push({ i: last, weight: 12, who: b, head: `${People[b].artist} still waiting for a win`, body: `${count(People[b].songs.length, "song")} over ${count(People[b].months.length, "month")}, and not one song of the month.`, open: () => openArtist(b) });
      return extra;
    };
    function edition(y, size) {
      const all = [...events.filter((e) => !y || y.at.includes(e.i)), ...quietNews(y)].sort((a, b) => b.weight - a.weight || a.i - b.i);
      // A good page is varied: one story per artist, and no kind of story twice until every kind has had a turn.
      const picked = [], used = new Set(), kinds = {};
      for (let round = 1; round <= 3 && picked.length < size; round++) for (const e of all) {
        if (picked.length === size) break;
        if (picked.includes(e) || (e.who && used.has(e.who)) || (e.kind && (kinds[e.kind] || 0) >= round)) continue;
        picked.push(e); used.add(e.who); kinds[e.kind] = (kinds[e.kind] || 0) + 1;
      }
      return picked;
    }
    function outlook() {
      const m = (+M[last].month.slice(5)) % 12 + 1, id = c.monthSeason(m), s = d.seasons[id].songs[0];
      return s && h("div", { cls: "outlook" }, h("h3", {}, `Outlook for ${MONTHS[m - 1]}`), h("p", {}, `A good chance of ${quoted(S[s.song].title)}, which has come back in ${s.years} of ${d.seasons[id].total} ${id === "autumn" ? "falls" : id + "s"}.`));
    }
    const headline = (e) => h("h3", {}, e.open ? h("button", { onclick: e.open }, e.head) : e.head);
    function paper(y) {
      const [lead, ...rest] = edition(y, 6);
      return h("div", { cls: "scene paper" }, h("p", { cls: "mast" }, "The Monthly Mix"),
        h("p", { cls: "date" }, h("span", {}, y ? `The ${y.year} edition` : "Collector\u2019s edition"), h("span", {}, y ? `${count(y.months, "playlist")}` : `${short(sum.first)} to ${short(sum.last)}`)),
        h("div", { cls: "lead" }, headline(lead), h("p", {}, lead.body)),
        h("div", { cls: "stories" }, rest.map((e) => h("div", {}, headline(e), h("p", {}, e.body))), !y && outlook()));
    }
    const press = h("div", {}, paper(null));
    const issue = h("select", { "aria-label": "Edition", onchange: () => press.replaceChildren(paper(d.years.find((y) => y.year === issue.value) || null)) },
      h("option", { value: "" }, "All years"), [...years].reverse().map((y) => h("option", { value: y }, y)));
    const front = block("Front page", "The biggest stories from your playlists. Pick a headline to see the song or artist behind it.", years.length > 1 && h("div", { cls: "tools" }, issue), press);

    // --- arcade ---------------------------------------------------------------
    const table = (title, rows) => rows.length > 0 && h("div", {}, h("h3", {}, title), h("ol", {}, rows.map(([name, value, open, by, when], i) =>
      h("li", {}, h("button", { onclick: open, "aria-label": `${i + 1}. ${name}${by ? ` by ${by}` : ""}, ${value}${when ? `, ${when}` : ""}` }, h("span", {}, `${i + 1}.`),
        h("span", {}, name, by && h("small", {}, by), when && h("small", {}, when)), h("span", {}, value))))));
    const dates = (s) => `${short(M[s.start].month)} to ${short(M[s.end].month)}`;
    const songRow = (k, value, when) => [S[k].title, value, () => trace(k), S[k].artist, when];
    const artistRow = (a, value, when) => [People[a].artist, value, () => openArtist(a), "", when];
    const arcade = (rows, title) => h("div", { cls: "scene arcade" }, h("p", { cls: "title" }, title), h("div", { cls: "tables" },
      table("Songs, months", d.leaderboard.filter((k) => S[k].count > 1).slice(0, rows).map((k) => songRow(k, S[k].count))),
      table("Artists, months", d.artists.slice(0, rows).map((a) => artistRow(a.key, a.count))),
      table("Songs, streak", d.streaks.slice(0, rows).map((k) => songRow(k, S[k].streak.length, dates(S[k].streak)))),
      table("Artists, streak", d.artist_records.streaks.slice(0, rows).map((a) => artistRow(a, People[a].streak.length, dates(People[a].streak))))),
      h("p", { cls: "coin" }, "Insert next month"));

    // --- departures -----------------------------------------------------------
    function flight(i) {
      const k = M[i].sotm, s = k && S[k], month = MONTHS[+M[i].month.slice(5) - 1].slice(0, 3);
      if (!s) return { i, cells: [month, "No song of the month", "", "", i === last ? "Not yet decided" : ""], kind: "wait" };
      const later = s.months.filter((x) => x > i), delay = s.wins[0] === i ? number(M[i].month) - number(M[s.months[0]].month) : 0;
      const status = i === last ? ["Now boarding", "wait"] : !later.length ? ["Gone", "gone"] : later.length === 1 ? [`Back ${short(M[later[0]].month)}`, "back"] : [`Back ${later.length} times`, "back"];
      return { i, k, cells: [month, s.title, s.artist, delay ? `${delay} mo` : "On time", status[0]], kind: status[1] };
    }
    const cls = ["", "song-name", "by", "late"];
    function rowsFor(list) {
      return list.map((i) => {
        const f = flight(i);
        return h(f.k ? "button" : "div", { cls: "flight", "aria-label": f.k ? `${at(i)}: ${f.cells[1]} by ${f.cells[2]}. ${f.cells[3] === "On time" ? "Won in its first month" : `Won after ${f.cells[3].replace("mo", "months")}`}. ${f.cells[4]}.` : null, onclick: f.k && (() => trace(f.k)) },
          f.cells.map((t, n) => h("span", { cls: n === 4 ? f.kind : cls[n] }, t)));
      });
    }
    async function flip(rows, alive) { // split-flap: letters shuffle, then settle
      const cells = rows.map((r) => [...r.children].map((el) => [el, el.textContent]));
      cells.flat().forEach(([el]) => { el.textContent = "\u00a0"; });
      for (const row of cells) {
        if (!still()) for (let n = 0; n < 6 && alive(); n++) {
          row.forEach(([el, t]) => { el.textContent = [...t].map((ch) => (/[\p{L}\p{N}]/u.test(ch) ? "ABCDEFGHKLMNPRSTUVXYZ0123456789"[Math.floor(Math.random() * 31)] : ch)).join(""); });
          await wait(38);
        }
        row.forEach(([el, t]) => { el.textContent = t; });
        if (alive()) await wait(still() ? 120 : 30);
      }
    }
    function departures() {
      const list = h("div", { cls: "flights" });
      let current = d.years[d.years.length - 1], turn = 0;
      const chips = h("div", { cls: "picker", role: "group", "aria-label": "Year" }, d.years.map((y) => h("button", { "data-y": y.year, onclick: () => show(y, true) }, y.year)));
      function show(y, moving) {
        current = y;
        const me = ++turn, rows = rowsFor(y.at);
        chips.querySelectorAll("button").forEach((b) => b.setAttribute("aria-pressed", b.dataset.y === y.year));
        list.replaceChildren(h("div", { cls: "flight labels", "aria-hidden": "true" }, ["Month", "Song", "Artist", "Delay", "Status"].map((t, n) => h("span", { cls: cls[n] === "song-name" ? "" : cls[n] || "" }, t))), ...rows);
        if (moving) flip(rows, () => me === turn && list.isConnected);
      }
      show(current);
      return h("div", { cls: "scene board" }, h("div", { cls: "top-line" }, h("span", {}, "Departures"), h("div", { cls: "picker" }, h("button", { onclick: () => show(current, true) }, "Replay")), chips), list);
    }
    const board = so && block("What happened next", "Every song of the month as a flight. Delay is how long it was around before it won. Status is what it did afterward.", departures());

    // --- superlatives ---------------------------------------------------------
    const R = d.artist_records, awards = [];
    const award = (title, list, why) => { if (list && list.length) awards.push({ title, a: list[0], why: why(People[list[0]]), next: list[1] }); };
    award("Most likely to return", d.artists.filter((a) => a.count > 1).map((a) => a.key), (p) => `In ${count(p.months.length, "playlist")}`);
    award("Most likely to succeed", so && R.winners, (p) => `${count(p.wins.length, "song")} of the month`);
    award("Always the bridesmaid", so && R.bridesmaids, (p) => `${count(p.months.length, "month")}, no song of the month`);
    award("Took over the room", R.takeovers, (p) => `${p.peak.count} of ${count(M[p.peak.month].size, "song")} in ${at(p.peak.month)}`);
    award("Best disappearing act", R.comebacks, (p) => `Gone for ${span(p.gap.away)}, back in ${at(p.gap.back)}`);
    award("Never called back", R.ghosted, (p) => `A regular until ${at(p.months[p.months.length - 1])}`);
    award("New kid in class", R.newcomers, (p) => `First seen in ${at(p.months[0])}, already in ${count(p.months.length, "playlist")}`);
    const pair = d.together.artists[0];
    const face = (names) => h("div", { cls: "face", "aria-hidden": "true" }, names);
    const awardCard = (w, plain) => h("div", { cls: "award" }, face(initials(People[w.a].artist)), h("h3", {}, w.title), h("div", { cls: "who" }, h("button", { onclick: () => openArtist(w.a) }, People[w.a].artist)), h("p", {}, w.why), !plain && w.next && h("p", {}, `Runner-up: ${People[w.next].artist}`));
    const friends = pair && h("div", { cls: "award" }, face("&"), h("h3", {}, "Best friends"), h("div", { cls: "who" }, pair.pair.flatMap((a, i) => [i ? " and " : "", h("button", { onclick: () => openArtist(a) }, People[a].artist)])), h("p", {}, `Together in ${count(pair.months.length, "playlist")}`));
    const superlatives = awards.length > 1 && block("Superlatives", "Awards for your artists. Pick a name to see their whole history.",
      h("div", { cls: "scene yearbook" }, h("p", { cls: "title" }, `Class of ${years[years.length - 1]}`), h("div", { cls: "awards" }, awards.map((w) => awardCard(w)), friends)));

    // --- season wheel ---------------------------------------------------------
    const firstYear = +sum.first.slice(0, 4), rings = +sum.last.slice(0, 4) - firstYear + 1;
    function wheel(months, wins, name) {
      const on = new Set(months), won = new Set(wins || []), size = (143 - 42) / rings, gap = Math.min(2, size * 0.15);
      const spot = (r, turn) => `${(160 + r * Math.sin(turn)).toFixed(2)} ${(160 - r * Math.cos(turn)).toFixed(2)}`;
      const svg = h("svg", { cls: "wheel", viewBox: "0 0 320 320", role: "img", "aria-label": `${name}: ${months.map((i) => short(M[i].month)).join(", ")}` });
      M.forEach((m, i) => {
        const k = +m.month.slice(5) - 1, r = 42 + (+m.month.slice(0, 4) - firstYear) * size, R2 = r + size - gap, a = k * Math.PI / 6 + 0.018, b = (k + 1) * Math.PI / 6 - 0.018;
        svg.append(h("path", { cls: `${m.season}${on.has(i) ? " on" : ""}`, d: `M${spot(r, a)}A${r} ${r} 0 0 1 ${spot(r, b)}L${spot(R2, b)}A${R2} ${R2} 0 0 0 ${spot(R2, a)}Z`,
          onpointermove: (e) => say(e, `${at(i)}: ${won.has(i) ? "song of the month" : on.has(i) ? "in the playlist" : "not there"}`), onpointerleave: quiet }));
      });
      MONTHS.forEach((n, k) => { const [x, y] = spot(151, (k + 0.5) * Math.PI / 6).split(" "); svg.append(h("text", { x, y: +y + 4 }, n[0])); });
      svg.append(h("text", { x: 160, y: 164, cls: "big" }, months.length), h("text", { x: 160, y: 178 }, months.length === 1 ? "month" : "months"));
      return svg;
    }
    function reliable(months) { // the calendar month this turns up in most dependably
      let best = null;
      for (let m = 1; m <= 12; m++) {
        const all = M.map((x, i) => i).filter((i) => +M[i].month.slice(5) === m), hit = all.filter((i) => months.includes(i)).length;
        if (hit > 1 && (!best || hit / all.length > best.hit / best.all || (hit / all.length === best.hit / best.all && hit > best.hit))) best = { m, hit, all: all.length };
      }
      return best && (best.hit === best.all && best.all > 2 ? `In every ${MONTHS[best.m - 1]} so far, ${best.hit} years running` : `Most reliable month: ${MONTHS[best.m - 1]}, ${best.hit} of ${count(best.all, "year")}`);
    }
    const dial = h("div", {});
    function turnTo(months, wins, name) {
      dial.replaceChildren(wheel(months, wins, name), h("p", { cls: "wheel-name" }, name), h("p", {}, reliable(months) || "No month has come up twice yet."),
        h("p", { cls: "soft" }, rings > 1 ? `Each ring is a year, from ${firstYear} in the middle to ${firstYear + rings - 1} at the edge.` : ""));
    }
    const choose = h("select", { "aria-label": "Artist on the wheel", onchange: () => { const p = People[choose.value]; turnTo(p.months, p.wins, p.artist); } }, d.artists.map((a) => h("option", { value: a.key }, a.artist)));
    const top = d.artists[0] && People[d.artists[0].key];
    if (top) turnTo(top.months, top.wins, top.artist);
    const seasons = (lists) => block("Around the year", "The wheel shows when an artist or song turns up, with every January in the same slice. The lists rank songs by how reliably they come back in one season and stay away the rest of the year.",
      h("div", { cls: "turn" }, h("div", { cls: "dial" }, h("div", { cls: "tools", style: "margin:0 0 1rem" }, choose), dial), lists));
    const spin = (key) => turnTo(S[key].months, S[key].wins, `${S[key].title}, ${S[key].artist}`);

    // --- garden ---------------------------------------------------------------
    const most = Math.max(...M.map((m) => m.size));
    function flower(g, x, y, room, m) { // outer petals are new songs, inner petals are returning ones
      const R1 = room * (0.36 + 0.64 * Math.sqrt(m.size / most)), old = m.size - m.new;
      const ring = (n, r, color) => {
        const wide = Math.min(r * 0.2, (Math.PI * r * 0.62 / n) * 1.45);
        for (let i = 0; i < n; i++) {
          g.save(); g.translate(x, y); g.rotate((i / n) * Math.PI * 2);
          g.beginPath(); g.ellipse(0, -r * 0.6, Math.max(wide, r * 0.022), r * 0.4, 0, 0, Math.PI * 2);
          g.fillStyle = color; g.fill(); g.lineWidth = Math.max(0.4, r * 0.012); g.strokeStyle = "#e4f1e6"; g.stroke(); g.restore();
        }
      };
      if (m.new) ring(m.new, R1, FILL[m.season]);
      if (old) ring(old, m.new ? R1 * 0.62 : R1, PALE[m.season]);
      g.beginPath(); g.arc(x, y, R1 * 0.17, 0, Math.PI * 2); g.fillStyle = "#fff3b8"; g.fill();
    }
    function plant(g, list, cols, W, top, cell, label) {
      const w = W / cols;
      list.forEach((slot, n) => {
        if (slot === null) return;
        const m = M[slot], x = (n % cols + 0.5) * w, y = top + Math.floor(n / cols) * cell + cell * 0.42, room = Math.min(w * 0.47, cell * 0.38);
        g.strokeStyle = "#2f7d4f"; g.lineWidth = Math.max(1.5, room * 0.05); g.beginPath(); g.moveTo(x, y + room * 0.3); g.lineTo(x, top + Math.floor(n / cols) * cell + cell * 0.94); g.stroke();
        flower(g, x, y, room, m);
        g.fillStyle = "#1f4a30"; g.textAlign = "left"; g.font = `600 ${label}px Archivo, Arial, sans-serif`; g.fillText(MONTHS[+m.month.slice(5) - 1].slice(0, 3), x + label * 0.45, top + Math.floor(n / cols) * cell + cell * 0.94);
      });
    }
    const slots = (y) => { const by = new Map(y.at.map((i) => [+M[i].month.slice(5) - 1, i])); return Array.from({ length: 12 }, (_, m) => (by.has(m) ? by.get(m) : null)); };
    function garden() {
      const canvas = h("canvas", { role: "img", "aria-label": `A garden with a flower for each month. The biggest is ${at(M.findIndex((m) => m.size === most))}, with ${count(most, "song")}.` });
      const box = h("div", { cls: "scene garden" }, canvas);
      let spots = [];
      const draw = () => {
        const W = box.clientWidth;
        if (!W) return;
        const cols = W < 620 ? 4 : 12, cell = W < 620 ? W / 4 * 1.35 : W / 12 * 1.5, head = 40, block = Math.ceil(12 / cols) * cell + head, H = d.years.length * block + 14;
        canvas.width = W * 2; canvas.height = H * 2;
        const g = canvas.getContext("2d");
        g.scale(2, 2); g.fillStyle = "#e4f1e6"; g.fillRect(0, 0, W, H);
        spots = [];
        d.years.forEach((y, n) => {
          g.fillStyle = "#1f4a30"; g.textAlign = "left"; g.font = "750 20px Archivo, Arial, sans-serif"; g.fillText(y.year, 16, n * block + 30);
          plant(g, slots(y), cols, W, n * block + head, cell, 13);
          slots(y).forEach((i, k) => i !== null && spots.push([(k % cols) * W / cols, n * block + head + Math.floor(k / cols) * cell, W / cols, cell, i]));
        });
      };
      new ResizeObserver(draw).observe(box);
      canvas.addEventListener("pointermove", (e) => {
        const r = canvas.getBoundingClientRect(), x = e.clientX - r.left, y = e.clientY - r.top, hit = spots.find(([a, b, w, t]) => x >= a && x < a + w && y >= b && y < b + t);
        if (hit) say(e, `${at(hit[4])}: ${M[hit[4]].new} new, ${M[hit[4]].size - M[hit[4]].new} returning`); else quiet();
      });
      canvas.addEventListener("pointerleave", quiet);
      return box;
    }

    // --- share cards ----------------------------------------------------------
    // Everything is drawn on a 1080 by 1350 area. The wallpaper size adds room above for the clock.
    function kit(g) {
      const face = (weight, width, size, family = 'Archivo, "Helvetica Neue", Arial, sans-serif') => { g.font = `${weight} ${width} ${size}px ${family}`; };
      const clip = (text, max) => {
        if (g.measureText(text).width <= max) return text;
        const chars = [...text];
        while (chars.length && g.measureText(chars.join("").trimEnd() + "\u2026").width > max) chars.pop();
        return chars.join("").trimEnd() + "\u2026";
      };
      const wrap = (text, max, lines) => {
        const out = [""];
        for (const word of text.split(/\s+/)) {
          const next = out[out.length - 1] ? `${out[out.length - 1]} ${word}` : word;
          if (g.measureText(next).width <= max) out[out.length - 1] = next;
          else if (!out[out.length - 1]) out[out.length - 1] = word;
          else out.push(word);
        }
        const kept = out.slice(0, lines);
        if (out.length > lines) kept[lines - 1] += ` ${out.slice(lines).join(" ")}`;
        return kept.map((l) => clip(l, max));
      };
      // Write wrapped lines and return where the next one would go.
      const write = (text, x, y, max, lines, step) => { const all = wrap(text, max, lines); all.forEach((l, n) => g.fillText(l, x, y + n * step)); return y + all.length * step; };
      return { face, clip, wrap, write };
    }
    const news1 = '"Playfair Display", Georgia, serif', news2 = 'Georgia, "Times New Roman", serif';
    const DESIGNS = {
      recap: { name: "Year recap", back: "#ffffff", draw: (g, y) => window.Almanac.drawYear(g, y, S, M) },
      album: { name: "Album track list", back: "#ffffff", draw(g, y) {
        const { face, clip } = kit(g);
        g.fillStyle = "#2b1b3d"; face(800, "expanded", 190); g.fillText(y.year, 52, 205);
        [0, 1].forEach((side) => {
          const x = 60 + side * 490;
          g.fillStyle = "#2b1b3d"; g.fillRect(x, 262, 470, 10); face(750, "normal", 40); g.fillText(side ? "Side B" : "Side A", x, 326);
          slots(y).slice(side * 6, side * 6 + 6).forEach((i, n) => {
            const top = 368 + n * 146, m = side * 6 + n + 1, s = i !== null && M[i].sotm && S[M[i].sotm];
            g.fillStyle = i === null ? "#e6e2eb" : FILL[M[i].season]; g.fillRect(x, top, 84, 84);
            g.fillStyle = i === null ? "#6b5f78" : TEXT[M[i].season]; g.textAlign = "center"; face(800, "normal", 42); g.fillText(m, x + 42, top + 57); g.textAlign = "left";
            g.fillStyle = "#2b1b3d"; face(700, "condensed", 38); g.fillText(clip(s ? s.title : i === null ? "No playlist" : count(M[i].size, "song"), 366), x + 104, top + 38);
            g.fillStyle = "#6b5f78"; face(500, "condensed", 31); g.fillText(clip(s ? s.artist : MONTHS[m - 1], 366), x + 104, top + 76);
          });
        });
        g.fillStyle = "#2b1b3d"; face(750, "expanded", 26); g.fillText("Mixtape Almanac", 60, 1306);
      } },
      paper: { name: "Front page", back: "#eceeec", draw(g, y) {
        const { face, write } = kit(g), [lead, ...rest] = edition(y, 5);
        g.fillStyle = "#1b1b1b"; g.textAlign = "center"; face(900, "normal", 116, news1); g.fillText("The Monthly Mix", 540, 158);
        g.fillRect(60, 196, 960, 2); g.fillRect(60, 252, 960, 2); face(400, "normal", 30, news2); g.fillText(`The ${y.year} edition`, 540, 235); g.textAlign = "left";
        face(900, "normal", 96, news1); let down = write(lead.head, 60, 364, 960, 4, 102);
        face(400, "normal", 36, news2); down = write(lead.body, 60, down - 30, 960, 4, 50);
        g.fillRect(60, down - 14, 960, 2);
        const left = 1262 - down, rows = Math.max(1, Math.min(Math.ceil(rest.length / 2), Math.floor(left / 215)));
        rest.slice(0, rows * 2).forEach((e, n) => {
          const x = 60 + (n % 2) * 495, top = down + 46 + Math.floor(n / 2) * (left / rows);
          g.fillStyle = "#1b1b1b"; face(900, "normal", 42, news1); const next = write(e.head, x, top, 455, 3, 46);
          face(400, "normal", 28, news2); write(e.body, x, next + 2, 455, Math.max(1, Math.floor((top + left / rows - next - 40) / 38)), 38);
        });
        face(400, "normal", 26, news2); g.fillText("Mixtape Almanac", 60, 1310);
      } },
      garden: { name: "Garden", back: "#e4f1e6", draw(g, y) {
        const { face } = kit(g);
        g.fillStyle = "#1f4a30"; face(800, "expanded", 130); g.fillText(y.year, 54, 160); face(500, "normal", 32); g.textAlign = "right";
        g.fillText("One petal per song", 1020, 112); g.fillText(count(y.songs, "song"), 1020, 156); g.textAlign = "left";
        g.save(); g.translate(30, 0); plant(g, slots(y), 4, 1020, 200, 350, 30); g.restore();
        g.fillStyle = "#1f4a30"; face(750, "expanded", 26); g.fillText("Mixtape Almanac", 60, 1306);
      } },
      artist: { name: "Artist wheel", back: "#ffffff", artist: true, draw(g, y, a) {
        const { face, write, clip } = kit(g), p = People[a], on = new Set(p.months), size = (400 - 118) / rings;
        g.fillStyle = "#2b1b3d"; face(800, "expanded", 88); let down = write(p.artist, 56, 142, 960, 2, 92);
        const cy = down + 372;
        M.forEach((m, i) => {
          const k = +m.month.slice(5) - 1, r = 118 + (+m.month.slice(0, 4) - firstYear) * size, s = k * Math.PI / 6 - Math.PI / 2 + 0.015, e = (k + 1) * Math.PI / 6 - Math.PI / 2 - 0.015;
          g.beginPath(); g.arc(540, cy, r, s, e); g.arc(540, cy, r + size - 4, e, s, true); g.closePath(); g.globalAlpha = on.has(i) ? 1 : 0.18; g.fillStyle = FILL[m.season]; g.fill(); g.globalAlpha = 1;
        });
        g.fillStyle = "#2b1b3d"; g.textAlign = "center"; face(600, "normal", 28);
        MONTHS.forEach((n, k) => { const t = (k + 0.5) * Math.PI / 6; g.fillText(n[0], 540 + 422 * Math.sin(t), cy - 422 * Math.cos(t) + 10); });
        face(800, "normal", 82); g.fillText(p.months.length, 540, cy + 18); face(600, "normal", 30); g.fillText(p.months.length === 1 ? "month" : "months", 540, cy + 56); g.textAlign = "left";
        const low = cy + 480; face(700, "normal", 36); g.fillText(clip(reliable(p.months) || `First heard in ${at(p.months[0])}`, 960), 60, Math.min(low, 1206));
        g.fillStyle = "#6b5f78"; face(500, "normal", 31); g.fillText(clip(`${count(p.songs.length, "song")}${so ? `, ${count(p.wins.length, "song")} of the month` : ""}. ${rings > 1 ? `Rings run from ${firstYear} to ${firstYear + rings - 1}.` : ""}`, 960), 60, Math.min(low, 1206) + 46);
        g.fillStyle = "#2b1b3d"; face(750, "expanded", 26); g.fillText("Mixtape Almanac", 60, 1312);
      } },
    };
    function paint(canvas, id, y, a, tall) {
      const go = () => {
        canvas.width = 1080; canvas.height = tall ? 1920 : 1350;
        const g = canvas.getContext("2d");
        g.fillStyle = DESIGNS[id].back; g.fillRect(0, 0, 1080, canvas.height);
        g.textBaseline = "alphabetic"; g.translate(0, tall ? 390 : 0); DESIGNS[id].draw(g, y, a);
      };
      go();
      return Promise.all(FONTS.map((f) => document.fonts.load(f))).then(go, () => {}); // again once the typefaces are ready
    }
    function maker() {
      const canvas = h("canvas", { role: "img" }), field = (label, el) => h("label", {}, label, el), change = () => update();
      const design = h("select", { onchange: change }, Object.entries(DESIGNS).map(([id, x]) => h("option", { value: id }, x.name)));
      const year = h("select", { onchange: change }, [...years].reverse().map((y) => h("option", { value: y }, y)));
      const who = h("select", { onchange: change }, d.artists.map((a) => h("option", { value: a.key }, a.artist)));
      const size = h("select", { onchange: change }, h("option", { value: "" }, "Post"), h("option", { value: "tall" }, "Phone wallpaper"));
      const yearField = field("Year", year), whoField = field("Artist", who);
      const file = () => `almanac-${design.value}-${DESIGNS[design.value].artist ? People[who.value].artist.replace(/[^\p{L}\p{N}]+/gu, "-").replace(/^-|-$/g, "") || "wheel" : year.value}${size.value ? "-wallpaper" : ""}.png`;
      function update() {
        const one = !!DESIGNS[design.value].artist;
        yearField.hidden = one; whoField.hidden = !one;
        canvas.setAttribute("aria-label", `${DESIGNS[design.value].name} for ${one ? People[who.value].artist : year.value}`);
        paint(canvas, design.value, d.years.find((y) => y.year === year.value), who.value, !!size.value);
      }
      update();
      return h("div", { cls: "maker" }, h("div", { cls: "card" }, canvas), h("form", { onsubmit: (e) => e.preventDefault() }, field("Design", design), yearField, whoField, field("Size", size),
        h("button", { cls: "button main", type: "button", onclick: () => canvas.toBlob((b) => save(file(), b, "image/png")) }, "Save image")));
    }
    const cards = block("Share cards", "Pictures to post, send or use as a wallpaper.", maker());

    // --- replay on the calendar -----------------------------------------------
    let playing = 0;
    async function replay(button, wall) {
      const me = ++playing, cells = [...wall.querySelectorAll(".cell[data-i]")].sort((a, b) => a.dataset.i - b.dataset.i);
      const stop = () => { cells.forEach((x) => x.classList.remove("wait", "pop")); button.textContent = "Replay"; };
      if (button.textContent === "Stop") { playing++; return stop(); }
      trace(null); button.textContent = "Stop";
      cells.forEach((x) => x.classList.add("wait"));
      for (const x of cells) {
        if (me !== playing || !wall.isConnected) return;
        x.classList.remove("wait"); x.classList.add("pop");
        await wait(Math.max(45, Math.min(170, 9000 / cells.length)));
      }
      if (me === playing) { playing++; stop(); }
    }

    // --- tap-through intro ----------------------------------------------------
    function tour() {
      const y = d.years[d.years.length - 1], slides = [];
      const add = (bg, ink, make) => slides.push({ bg, ink, make });
      add("#2b1b3d", "#ffffff", () => h("div", {}, h("div", { cls: "tiles", "aria-hidden": "true" }, d.years.slice(-6).flatMap((q) => slots(q).map((i, n) => h("i", { cls: i === null ? "blank" : `${M[i].season} in`, style: `animation-delay:${n * 40 + (+q.year - +years[0]) * 90}ms` })))),
        h("h2", {}, `${count(sum.months, "month")} of your music`), h("p", {}, `${count(sum.songs, "song")} by ${count(sum.artists, "artist")}, from ${at(0)} to ${at(last)}.`)));
      add("#eceeec", "#1b1b1b", () => { const lead = edition(null, 1)[0]; return h("div", { cls: "scene paper in" }, h("p", { cls: "mast" }, "The Monthly Mix"), h("p", { cls: "date" }, h("span", {}, "Your biggest story")), h("div", { cls: "lead" }, h("h3", {}, lead.head), h("p", {}, lead.body))); });
      add("#12083a", "#ffffff", () => { const x = arcade(5, "High scores"); x.classList.add("in"); x.querySelectorAll(".tables > *").forEach((t, n) => n > 1 && t.remove()); return x; });
      if (awards.length > 1) add("#6d1f34", "#ffffff", () => h("div", { cls: "scene yearbook in" }, h("p", { cls: "title" }, "Superlatives"), h("div", { cls: "awards" }, awards.filter((w, n, all) => all.findIndex((q) => q.a === w.a) === n).slice(0, 4).map((w) => awardCard(w, true)))));
      if (so) add("#15181c", "#ffffff", (alive) => { const rows = rowsFor(y.at); flip(rows, alive); return h("div", { cls: "scene board" }, h("div", { cls: "top-line" }, h("span", {}, `Departures ${y.year}`)), h("div", { cls: "flights" }, rows)); });
      if (top && rings > 1) add("#ffffff", "#2b1b3d", () => h("div", { cls: "in" }, wheel(top.months, top.wins, top.artist), h("h2", {}, top.artist), h("p", {}, `Your most present artist. ${reliable(top.months) || `In ${count(top.months.length, "playlist")}`}.`)));
      add("#e4f1e6", "#1f4a30", () => { const canvas = h("canvas", { role: "img", "aria-label": `Your ${y.year} garden, one petal per song` }); paint(canvas, "garden", y); return h("div", { cls: "scene garden in" }, canvas, h("button", { cls: "keep", onclick: () => canvas.toBlob((b) => save(`almanac-garden-${y.year}.png`, b, "image/png")) }, "Save image")); });

      const box = h("dialog", { cls: "tour", "aria-label": "Intro to your almanac" }), stage = h("div", {}), marks = h("div", { cls: "bars-top", "aria-hidden": "true" }, slides.map(() => h("i")));
      let now = 0, turn = 0;
      const back = h("button", { onclick: () => go(now - 1) }, "Back"), skip = h("button", { onclick: () => box.close() }, "Skip"), next = h("button", { cls: "next", onclick: () => (now === slides.length - 1 ? box.close() : go(now + 1)) });
      const controls = h("div", { cls: "controls" }, back, skip, next);
      function go(n) {
        now = Math.max(0, Math.min(slides.length - 1, n));
        const me = ++turn, s = slides[now];
        box.style.cssText = `background:${s.bg};color:${s.ink};--tour-bg:${s.bg};--tour-ink:${s.ink};--ink:${s.ink};--paper:${s.bg}`;
        [...marks.children].forEach((x, i) => x.classList.toggle("done", i <= now));
        stage.replaceChildren(h("div", { cls: "slide" }, s.make(() => me === turn && box.open)));
        // Names are not links here: the report itself is one tap away.
        stage.querySelectorAll("button:not(.keep)").forEach((b) => { b.tabIndex = -1; b.style.pointerEvents = "none"; });
        back.disabled = now === 0; skip.hidden = now === slides.length - 1; next.textContent = now === slides.length - 1 ? "See the full report" : "Next";
        next.focus({ preventScroll: true });
      }
      stage.addEventListener("click", (e) => !e.target.closest(".keep") && (e.clientX < innerWidth * 0.3 ? go(now - 1) : now < slides.length - 1 && go(now + 1)));
      box.addEventListener("keydown", (e) => { if (e.key === "ArrowRight" && now < slides.length - 1) go(now + 1); if (e.key === "ArrowLeft") go(now - 1); });
      box.addEventListener("close", () => { turn++; box.remove(); });
      box.append(marks, stage, controls);
      document.body.append(box);
      box.showModal(); go(0);
    }
    const welcome = () => { if (!toured) { toured = true; tour(); } };

    return { front, arcade: () => arcade(8, "Hall of fame"), board, superlatives, seasons, spin, wheel, reliable, garden, cards, replay, tour, welcome };
  };
})();
