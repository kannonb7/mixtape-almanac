// Draws a report from the statistics the Python package produces.
// Used by the webpage and by the standalone report file. No dependencies.
(function () {
  "use strict";
  const MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];
  const SEASONS = [["winter", "Winter"], ["spring", "Spring"], ["summer", "Summer"], ["autumn", "Fall"]];

  // Text always goes in as text, never as HTML: song and playlist names come from a file.
  function h(tag, props, ...kids) {
    const svg = ["svg", "rect", "text", "line", "g"].includes(tag);
    const el = svg ? document.createElementNS("http://www.w3.org/2000/svg", tag) : document.createElement(tag);
    for (const [k, v] of Object.entries(props || {})) {
      if (v == null || v === false) continue;
      if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
      else el.setAttribute(k === "cls" ? "class" : k, v === true ? "" : v);
    }
    el.append(...kids.flat().filter((x) => x != null && x !== false));
    return el;
  }
  const count = (n, one, many) => `${n.toLocaleString("en-US")} ${n === 1 ? one : many || one + "s"}`;
  const long = (ym) => `${MONTHS[+ym.slice(5) - 1]} ${ym.slice(0, 4)}`;
  const short = (ym) => `${MONTHS[+ym.slice(5) - 1].slice(0, 3)} ${ym.slice(0, 4)}`;
  const span = (months) => (months < 24 ? count(months, "month") : count(Math.floor(months / 12), "year") + (months % 12 ? ` ${count(months % 12, "month")}` : ""));
  const pct = (x) => `${Math.round(x * 100)}%`;

  // Dates can be a year, a month or a day: 1977, 1977-02 or 1977-02-04.
  const day = (d) => (d.length < 7 ? d : d.length < 10 ? short(d) : `${MONTHS[+d.slice(5, 7) - 1].slice(0, 3)} ${+d.slice(8)}, ${d.slice(0, 4)}`);

  // `extra` is an optional element to place after the songs of the month.
  function render(d, root, extra) {
    const S = d.songs, M = d.months, sum = d.summary;
    let traced = null;
    const at = (i) => long(M[i].month);
    const by = (key) => [h("span", { cls: "t" }, S[key].title), h("span", { cls: "a" }, S[key].artist)];

    // --- tooltip
    document.querySelectorAll(".tip, .trace, .sheet").forEach((x) => x.remove());
    const tip = h("div", { cls: "tip", hidden: true });
    const bar = h("div", { cls: "trace", hidden: true, role: "region", "aria-label": "Traced song" });
    const sheet = h("dialog", { cls: "sheet", "aria-label": "Artist", onclick: (e) => { if (e.target === sheet) sheet.close(); } });
    document.body.append(tip, bar, sheet);
    const say = (e, text) => {
      tip.hidden = !text;
      if (!text) return;
      tip.textContent = text;
      const w = tip.offsetWidth, x = Math.min(e.clientX + 14, innerWidth - w - 8);
      tip.style.left = `${Math.max(8, x)}px`;
      tip.style.top = `${e.clientY > 70 ? e.clientY - tip.offsetHeight - 12 : e.clientY + 18}px`;
    };
    const quiet = () => { tip.hidden = true; };

    // --- the strip: one tick per month
    function strip(months, wins) {
      const has = new Set(months), won = new Set(wins || []), n = M.length;
      const svg = h("svg", { cls: "strip", viewBox: `0 0 ${n * 10} 26`, preserveAspectRatio: "none", "aria-hidden": "true" });
      M.forEach((m, i) => {
        const on = has.has(i), tall = won.has(i);
        svg.append(h("rect", { x: i * 10 + 1, width: 8, y: on ? (tall ? 0 : 8) : 21, height: on ? (tall ? 26 : 18) : 5, cls: on ? `on ${m.season}` : "off" }));
      });
      svg.addEventListener("pointermove", (e) => {
        const r = svg.getBoundingClientRect(), i = Math.min(n - 1, Math.max(0, Math.floor(((e.clientX - r.left) / r.width) * n)));
        say(e, `${at(i)}: ${won.has(i) ? "song of the month" : has.has(i) ? "in the playlist" : "not there"}`);
      });
      svg.addEventListener("pointerleave", quiet);
      return svg;
    }

    function trace(key) {
      traced = key;
      const on = new Set(key ? S[key].months : []), won = new Set(key ? S[key].wins : []);
      root.querySelectorAll(".cell[data-i]").forEach((c) => {
        c.classList.toggle("lit", on.has(+c.dataset.i));
        c.classList.toggle("won", won.has(+c.dataset.i));
      });
      bar.hidden = !key;
      if (!key) return;
      const s = S[key];
      bar.replaceChildren(h("div", {},
        h("div", {}, h("strong", {}, s.title), person(artistOf(key)), `, ${count(s.count, "month")}`),
        strip(s.months, s.wins),
        h("div", { cls: "acts" },
          h("button", { cls: "link", onclick: () => root.querySelector(".wall").scrollIntoView({ block: "center" }) }, "Show on calendar"),
          s.uri && h("a", { href: `https://open.spotify.com/track/${encodeURIComponent(s.uri)}`, target: "_blank", rel: "noreferrer" }, "Open in Spotify"),
          h("button", { cls: "link", onclick: () => trace(null) }, "Clear"))));
    }
    const pick = (key) => ({ onclick: () => trace(key) });
    const line = (key, text) => h("button", { cls: "line", ...pick(key) }, by(key), h("span", { cls: "d" }, text));
    const group = (title, rows, empty) => h("div", {}, h("h3", {}, title), rows.length ? rows : h("p", { cls: "none-yet" }, empty));
    const block = (title, intro, ...kids) => h("section", { cls: "block", id: title.toLowerCase().replace(/[^a-z0-9]+/g, "-") }, h("h2", {}, title), intro && h("p", { cls: "soft" }, intro), ...kids);
    const seasonKey = () => SEASONS.map(([id, name]) => h("span", { cls: id }, h("i"), name));

    // --- artist pages
    const People = d.people, artistOf = (key) => key.slice(key.indexOf("|") + 1);
    const person = (a) => People[a] ? h("button", { cls: "link artist", onclick: () => openArtist(a) }, People[a].artist) : "";
    const artistLine = (a, text) => h("button", { cls: "line", onclick: () => openArtist(a) }, h("span", { cls: "t" }, People[a].artist), h("span", { cls: "d" }, text));
    const monthLine = (i, ...text) => h("div", { cls: "line still" }, h("span", { cls: "t" }, at(i)), h("span", { cls: "d" }, text));
    const run = (s) => `${s.length} in a row, ${short(M[s.start].month)} to ${short(M[s.end].month)}`;
    function openArtist(a) {
      const p = People[a], last = p.months[p.months.length - 1];
      sheet.replaceChildren(h("div", { cls: "inside" },
        h("div", { cls: "row spread" }, h("h2", {}, p.artist), h("button", { cls: "button", onclick: () => sheet.close() }, "Close")),
        h("p", {}, `${count(p.months.length, "month")}, ${count(p.songs.length, "song")}${so ? `, ${count(p.wins.length, "song")} of the month` : ""}. `,
          p.months.length > 1 ? `First in ${at(p.months[0])}, most recently in ${at(last)}.` : `Only in ${at(last)}.`),
        strip(p.months, p.wins),
        h("dl", { cls: "facts" },
          h("div", {}, h("dt", {}, "Biggest month"), h("dd", {}, `${at(p.peak.month)}, ${count(p.peak.count, "song")}`)),
          h("div", {}, h("dt", {}, "Longest streak"), h("dd", {}, p.streak.length > 1 ? run(p.streak) : "Never two months in a row")),
          p.wins.length > 0 && h("div", {}, h("dt", {}, "Songs of the month"), h("dd", {}, p.wins.map((i) => `${S[M[i].sotm].title} (${short(M[i].month)})`).join(", ")))),
        table([["Song"], ["First month"], ["Months", 1]], p.songs.map((k) => h("tr", {},
          h("td", {}, h("button", { cls: "link", onclick: () => { sheet.close(); trace(k); } }, S[k].title)), h("td", {}, short(M[S[k].months[0]].month)), h("td", { cls: "num" }, S[k].count))))));
      if (!sheet.open) sheet.showModal();
      sheet.scrollTop = 0;
    }

    // --- header
    const head = h("header", { cls: "head" },
      h("h1", {}, M.length === 1 ? long(sum.first) : `${long(sum.first)} to ${long(sum.last)}`),
      h("p", {}, `${count(sum.months, "monthly playlist")}, ${count(sum.songs, "song")}, ${count(sum.artists, "artist")}. `,
        `${pct(sum.one_month_songs / sum.songs)} of the songs lasted a single month.`,
        sum.gaps.length ? ` No playlist for ${sum.gaps.length > 4 ? count(sum.gaps.length, "month") : sum.gaps.map(short).join(", ")}.` : ""));

    // --- calendar wall
    const index = new Map(M.map((m, i) => [m.month, i]));
    const wall = h("div", { cls: "wall" }, h("div", { cls: "year months", "aria-hidden": "true" }, h("span"), MONTHS.map((m) => h("span", {}, m.slice(0, 3)))));
    for (let y = +sum.first.slice(0, 4); y <= +sum.last.slice(0, 4); y++) {
      const row = h("div", { cls: "year" }, h("div", { cls: "label" }, y));
      MONTHS.forEach((name, m) => {
        const i = index.get(`${y}-${String(m + 1).padStart(2, "0")}`);
        if (i === undefined) return row.append(h("div", { cls: "cell none" }, h("span", { cls: "m soft" }, name.slice(0, 3))));
        const key = M[i].sotm, s = key && S[key];
        row.append(h("button", {
          cls: `cell ${M[i].season}`, "data-i": i, "aria-label": `${at(i)}: ${s ? `${s.title} by ${s.artist}` : count(M[i].size, "song")}`,
          onclick: () => key && trace(key), onpointermove: (e) => say(e, `${at(i)}: ${count(M[i].size, "song")}, ${M[i].new} new`), onpointerleave: quiet,
        }, h("span", { cls: "m" }, name.slice(0, 3)), s ? [h("span", { cls: "t" }, s.title), h("span", { cls: "a" }, s.artist)] : h("span", { cls: "t" }, count(M[i].size, "song"))));
      });
      wall.append(row);
    }
    wall.append(h("div", { cls: "key" }, seasonKey(),
      h("span", { cls: "soft" }, `${sum.has_sotm ? "Each square is that month\u2019s song. " : ""}Pick any song on this page to light up the months it was in.${sum.has_sotm ? " A star marks a song of the month." : ""}`)));

    // --- leaderboard
    const board = h("ol", { cls: "list" });
    const boardRow = (key, i) => h("li", {}, h("button", { cls: "song", ...pick(key) }, h("span", { cls: "n" }, i + 1), h("span", {}, by(key)), strip(S[key].months, S[key].wins), h("span", { cls: "v" }, count(S[key].count, "month"))));
    d.leaderboard.slice(0, 10).forEach((k, i) => board.append(boardRow(k, i)));
    const more = d.leaderboard.length > 10 && h("div", { cls: "tools" }, h("button", { cls: "button", onclick: (e) => {
      d.leaderboard.slice(10).forEach((k, i) => board.append(boardRow(k, i + 10)));
      e.target.remove();
    } }, `Show top ${d.leaderboard.length}`));

    // --- records
    const from = (k) => { const s = S[k].streak; return `${s.length} in a row, ${short(M[s.start].month)} to ${short(M[s.end].month)}`; };
    const records = h("div", { cls: "cols" },
      group("Longest streaks", d.streaks.slice(0, 5).map((k) => line(k, from(k))), "No song has appeared two months in a row."),
      group("Biggest comebacks", d.comebacks.slice(0, 5).map((k) => { const c = S[k].comeback; return line(k, `Gone for ${span(c.away)}, back in ${short(M[c.back].month)}`); }), "No song has left and come back."),
      group("Still going", d.current_streaks.map((x) => line(x.song, `${x.length} in a row as of ${short(sum.last)}`)), "Nothing in your latest playlist was in the one before."));

    // --- song of the month
    const so = d.sotm;
    const sotm = so && block("Songs of the month",
      `${so.instant} of your ${count(so.winners, "winning song")} won in the first month you added them. ${so.judged ? `${so.gone_next_month} of ${so.judged} were gone from the next playlist.` : ""}`,
      h("div", { cls: "cols" },
        h("div", {}, h("h3", {}, "Artists with the most wins"), h("table", { cls: "data" }, h("tbody", {}, so.artists.slice(0, 6).map((a) => h("tr", {}, h("td", {}, a.artist), h("td", { cls: "num" }, count(a.wins, "win"))))))),
        so.repeat.length > 0 && group("Won more than once", so.repeat.slice(0, 4).map((r) => line(r.song, S[r.song].wins.map((i) => short(M[i].month)).join(", ")))),
        group("Slowest to win", so.slow_burns.slice(0, 4).map((r) => line(r.song, `Around for ${span(r.waited)} before winning ${short(M[r.first_win].month)}`)), "Every winner won in its first month."),
        group("Stuck around after winning", so.lasting.slice(0, 4).map((r) => line(r.song, `${count(r.after, "more month")} after ${short(M[r.first_win].month)}`)), "No winner has appeared again."),
        group("Full of other months\u2019 winners", so.hosts.map((x) => monthLine(x.month, x.songs.map((k) => `${S[k].title} (${S[k].wins.map((i) => short(M[i].month)).join(", ")})`).join(", "))), "No winner has appeared in another month."),
        group("Always there, never won", so.never_won.slice(0, 4).map((k) => line(k, `${count(S[k].count, "month")}, no wins`)), "Every song you kept has won.")));

    // --- genres and release dates of songs of the month
    const g = so && so.genres;
    const genres = g && block("Your song of the month genre, month by month",
      `The most common genre among each calendar month\u2019s winners, across all your years. Genres describe the artist, and an artist can have up to three.${g.known < g.months ? ` Known for ${g.known} of ${g.months} winners.` : ""}`,
      h("ul", { cls: "names genres" }, g.calendar.map((c) => h("li", { cls: `solid ${monthSeason(c.month)}` },
        h("span", { cls: "m" }, MONTHS[c.month - 1]), h("span", { cls: "g" }, c.genre || (c.winners ? "No repeats" : "Unknown")), c.genre && h("span", { cls: "m" }, `${c.count} of ${c.winners}`)))),
      h("h3", { cls: "gap" }, "Most common overall"), bar2(g.top.map((x) => [x.genre, x.count])));
    function monthSeason(m) {
      const north = SEASONS[Math.floor((m % 12) / 3)][0];
      return sum.hemisphere === "south" ? { winter: "summer", spring: "autumn", summer: "winter", autumn: "spring" }[north] : north;
    }
    function bar2(rows) {
      const max = Math.max(...rows.map((r) => r[1]));
      return h("table", { cls: "bars" }, h("tbody", {}, rows.map(([name, n]) => h("tr", {}, h("th", { scope: "row" }, name), h("td", {}, h("div", { style: `width:${n / max * 100}%` })), h("td", { cls: "num" }, n)))));
    }
    const age = so && so.ages;
    const ages = age && block("How old your songs of the month were",
      [age.exact ? `${age.same_month.length} of ${count(age.exact, "winner")} came out the same month they won.` : "",
        age.typical === null ? "" : age.typical === 0 ? "The typical winner was brand new." : `The typical winner was ${span(age.typical)} old.`,
        age.dated < age.months ? `Release dates are known for ${age.dated} of ${age.months}.` : ""].filter(Boolean).join(" "),
      h("div", { cls: "cols" },
        group("Won the month they came out", age.same_month.slice(-6).reverse().map((x) => line(x.song, `Released ${day(x.released)}`)), "No winner has been that new."),
        group("Oldest songs of the month", age.oldest.map((x) => line(x.song, `Released ${day(x.released)}, won ${short(M[x.month].month)}`)), ""),
        h("div", {}, h("h3", {}, "By decade"), bar2(age.decades.map((x) => [`${x.decade}s`, x.count])))));

    // --- seasons
    const seasons = block("Songs that belong to a season",
      "Ranked by how reliably a song comes back in that season and stays away the rest of the year, so year-round favorites don\u2019t take over.",
      h("div", { cls: "cols four" }, SEASONS.map(([id, name]) => {
        const s = d.seasons[id];
        return h("div", { cls: `season ${id}` }, h("h3", {}, name), s.songs.length ? s.songs.map((r) => line(r.song,
          `${r.years} of ${s.total} ${id === "autumn" ? (s.total === 1 ? "fall" : "falls") : name.toLowerCase() + (s.total === 1 ? "" : "s")}, ${r.elsewhere ? `${r.elsewhere} of ${s.others} other seasons` : "never outside it"}`))
          : h("p", { cls: "none-yet" }, s.total < 2 ? `Needs playlists from two different ${id === "autumn" ? "falls" : name.toLowerCase() + "s"}.` : `No song has come back for a second ${name.toLowerCase()} yet.`));
      })));

    // --- on this month
    const today = new Date().getMonth(), has = (m) => M.some((x) => +x.month.slice(5) === m + 1);
    const nowMonth = has(today) ? today : +M[M.length - 1].month.slice(5) - 1;
    const pages = h("div", { cls: "cols years" });
    const chooser = h("select", { "aria-label": "Month", onchange: () => fillMonth(+chooser.value) }, MONTHS.map((n, m) => has(m) && h("option", { value: m, selected: m === nowMonth }, n)));
    function fillMonth(m) {
      const here = M.map((x, i) => i).filter((i) => +M[i].month.slice(5) === m + 1).reverse();
      pages.replaceChildren(...here.map((i) => {
        const win = M[i].sotm, inside = Object.keys(S).filter((k) => k !== win && S[k].months.includes(i)).sort((a, b) => S[b].count - S[a].count || S[a].title.localeCompare(S[b].title));
        const note = (k) => S[k].count === 1 ? "Only this month" : S[k].months[0] === i ? `New, stayed for ${count(S[k].count, "month")} in all` : `Also in ${count(S[k].count - 1, "other month")}`;
        return h("div", { cls: `season ${M[i].season}` }, h("h3", {}, M[i].month.slice(0, 4)),
          win && line(win, "Song of the month"), inside.slice(0, 4).map((k) => line(k, note(k))),
          h("p", { cls: "none-yet" }, `${count(M[i].size, "song")} in all, ${M[i].new} new`));
      }));
    }
    fillMonth(nowMonth);
    const thisMonth = block("On this month", "The same month in every year, newest first: the winner, then the songs that lasted longest.", h("div", { cls: "tools" }, chooser), pages);

    // --- how mixed each month was
    const v = d.variety;
    const mixed = v.most.length > 0 && block("Mixed months and one-artist months", "Scored by the chance that two songs picked at random are by different artists, so long and short playlists compare fairly.",
      h("div", { cls: "cols" },
        group("Most varied", v.most.map((i) => monthLine(i, `${count(M[i].artists, "artist")} across ${count(M[i].size, "song")}`)), ""),
        group("Most homogenous", v.least.map((i) => monthLine(i, `${M[i].main_count} of ${count(M[i].size, "song")} by `, person(M[i].main_artist))), ""),
        group("Biggest discovery months", v.discovery.map((i) => monthLine(i, `${M[i].new_artists} of ${count(M[i].artists, "artist")} ${M[i].new_artists === 1 ? "was" : "were"} new to you`)), "No new artists after the first month.")));

    // --- things that go together
    const join = (list) => list.length > 4 ? `${list.slice(0, 3).map((i) => short(M[i].month)).join(", ")} and ${list.length - 3} more` : list.map((i) => short(M[i].month)).join(", ");
    const both = (x, y) => h("span", { cls: "t" }, x, " and ", y);
    const together = block("What goes together", null, h("div", { cls: "cols" },
      group("Artists who share the most playlists", d.together.artists.map((x) => h("div", { cls: "line still" }, both(person(x.pair[0]), person(x.pair[1])), h("span", { cls: "d" }, `${count(x.months.length, "month")} together`))), "No two artists have shared two playlists."),
      group("Songs that share the most playlists", d.together.songs.map((x) => h("div", { cls: "line still" }, both(...x.pair.map((k) => h("button", { cls: "link", ...pick(k) }, S[k].title))),
        h("span", { cls: "a" }, [...new Set(x.pair.map((k) => S[k].artist))].join(" and ")), h("span", { cls: "d" }, `${count(x.months.length, "month")} together: ${join(x.months)}`))), "No two songs have shared two playlists."),
      group("Same title, different artists", d.same_title.map((x) => h("div", { cls: "line still" }, h("span", { cls: "t" }, x.title), h("span", { cls: "d" }, x.songs.flatMap((k, i) => [i ? ", " : "", h("button", { cls: "link", ...pick(k) }, S[k].artist)])))), "Every title belongs to one artist.")));

    // --- eras
    const eras = d.eras.length > 0 && block("Your eras",
      "Stretches when you kept returning to the same artists. The breaks come from the playlists themselves and are only shown when they beat shuffled months.",
      h("div", { cls: "eras" }, d.eras.map((e) => h("div", { cls: "era", style: `flex: ${e.end - e.start + 1} 1 0` },
        h("h3", {}, e.artists.join(", ")), h("div", { cls: "d" }, `${short(M[e.start].month)} to ${short(M[e.end].month)}`),
        h("ul", {}, e.songs.map((k) => h("li", {}, h("button", { cls: "link", ...pick(k) }, S[k].title))))))));

    // --- new songs
    const months = M.length > 1 && block("New songs and returning songs",
      d.adventurous && `${at(d.adventurous.most)} was your most adventurous month: ${pct(M[d.adventurous.most].new_share)} of it was new. ${at(d.adventurous.least)} was the least, at ${pct(M[d.adventurous.least].new_share)}.`,
      h("div", { cls: "key" }, h("span", { cls: "new" }, h("i"), "New"), h("span", { cls: "old" }, h("i"), "Returning")), bars());
    function bars() {
      const W = 1100, H = 240, L = 34, max = Math.max(...M.map((m) => m.size));
      const step = [1, 2, 5, 10, 20, 25, 50, 100, 200, 500, 1000].find((s) => max / s <= 4) || 2000;
      const y = (v) => H - (v / max) * (H - 12), w = (W - L) / M.length, bw = Math.min(24, Math.max(2, w - 3));
      const svg = h("svg", { viewBox: `0 0 ${W} ${H + 24}`, role: "img", "aria-label": "New and returning songs in each monthly playlist" });
      for (let v = 0; v <= max; v += step) svg.append(h("line", { cls: "grid", x1: L, x2: W, y1: y(v), y2: y(v) }), h("text", { x: L - 8, y: y(v) + 4, "text-anchor": "end" }, v));
      let year = "";
      M.forEach((m, i) => {
        const x = L + i * w + (w - bw) / 2, old = m.size - m.new;
        if (old) svg.append(h("rect", { cls: "old", x, width: bw, y: y(old), height: H - y(old) }));
        if (m.new) svg.append(h("rect", { cls: "new", x, width: bw, y: y(m.size), height: Math.max(1, y(old) - y(m.size) - (old ? 2 : 0)) }));
        if (m.month.slice(0, 4) !== year) svg.append(h("text", { x: L + i * w, y: H + 18 }, (year = m.month.slice(0, 4))));
        svg.append(h("rect", { cls: "hot", x: L + i * w, width: w, y: 0, height: H, onpointermove: (e) => say(e, `${at(i)}: ${m.new} new, ${old} returning`), onpointerleave: quiet }));
      });
      return h("div", { cls: "chart" }, svg);
    }

    // --- similarity
    const similar = M.length > 3 && block("Which months sound alike", "Darker squares are pairs of playlists that share more songs.", heat());
    function heat() {
      const n = M.length, all = d.similarity.flatMap((r, i) => r.filter((_, j) => j < i)).sort((a, b) => a - b);
      const top = Math.max(0.05, all[Math.floor(all.length * 0.99)] || 0);
      const c = h("canvas", { width: n * 8, height: n * 8, role: "img", "aria-label": "Grid comparing every pair of monthly playlists" });
      const draw = () => {
        const css = getComputedStyle(document.documentElement), g = c.getContext("2d");
        g.fillStyle = css.getPropertyValue("--wash"); g.fillRect(0, 0, c.width, c.height);
        g.fillStyle = css.getPropertyValue("--ink");
        d.similarity.forEach((r, i) => r.forEach((v, j) => { if (i !== j && v) { g.globalAlpha = Math.min(1, v / top); g.fillRect(j * 8, i * 8, 8, 8); } }));
        g.globalAlpha = 1;
      };
      draw();
      matchMedia("(prefers-color-scheme: dark)").addEventListener("change", draw);
      c.addEventListener("pointermove", (e) => {
        const r = c.getBoundingClientRect(), j = Math.floor(((e.clientX - r.left) / r.width) * n), i = Math.floor(((e.clientY - r.top) / r.height) * n);
        if (!M[i] || !M[j]) return quiet();
        const shared = i === j ? 0 : Object.values(S).filter((s) => s.months.includes(i) && s.months.includes(j)).length;
        say(e, i === j ? at(i) : `${short(M[i].month)} and ${short(M[j].month)}: ${count(shared, "shared song")}`);
      });
      c.addEventListener("pointerleave", quiet);
      const ticks = M.flatMap((m, i) => (i === 0 || m.month.slice(0, 4) !== M[i - 1].month.slice(0, 4) ? [[i / n * 100, m.month.slice(0, 4)]] : []));
      return h("div", { cls: "compare" },
        h("div", {}, h("div", { cls: "heat" },
          h("div", { cls: "ys", "aria-hidden": "true" }, ticks.map(([p, t]) => h("span", { style: `top:${p}%` }, t))), c,
          h("div", { cls: "xs", "aria-hidden": "true" }, ticks.map(([p, t]) => h("span", { style: `left:${p}%` }, t)))),
          h("div", { cls: "key soft" }, h("span", {}, "Nothing shared", h("span", { cls: "ramp" }), "Most shared"))),
        h("div", {}, h("h3", {}, "Most alike, at least three months apart"), d.twins.length ? h("table", { cls: "data" }, h("tbody", {}, d.twins.map((t) => h("tr", {},
          h("td", {}, `${short(M[t.a].month)} and ${short(M[t.b].month)}`), h("td", { cls: "num" }, `${pct(t.similarity)} shared`))))) : h("p", { cls: "none-yet" }, "No two distant months share a song.")));
    }

    // --- years and artists
    const table = (heads, rows) => h("div", { cls: "scroll" }, h("table", { cls: "data" }, h("thead", {}, h("tr", {}, heads.map(([t, num]) => h("th", { cls: num && "num" }, t)))), h("tbody", {}, rows)));
    const years = d.years.length > 1 && block("Year by year", null, table(
      [["Year"], ["Most kept song"], ["Most present artist"], ["Songs", 1], ["New to you", 1]],
      d.years.map((y) => h("tr", {}, h("td", {}, y.year),
        h("td", {}, h("button", { cls: "link", ...pick(y.song) }, S[y.song].title), h("div", { cls: "soft" }, `${S[y.song].artist}, ${y.song_months} of ${count(y.months, "month")}`)),
        h("td", {}, y.artist, h("div", { cls: "soft" }, `${y.artist_months} of ${count(y.months, "month")}`)), h("td", { cls: "num" }, y.songs), h("td", { cls: "num" }, y.discovered)))));
    const rec = d.artist_records;
    const artists = block("Your artists", "Ranked by how many monthly playlists they appear in. Pick any artist to see their whole history.", table(
      [["Artist"], ["When"], ["Months", 1], ["Different songs", 1], ...(so ? [["Wins", 1]] : [])],
      d.artists.slice(0, 15).map((a) => h("tr", {}, h("td", {}, person(a.key)), h("td", { style: "width:45%" }, strip(a.months)), h("td", { cls: "num" }, a.count), h("td", { cls: "num" }, a.songs), so && h("td", { cls: "num" }, a.wins)))),
      h("div", { cls: "cols" },
        group("Artist takeovers", rec.takeovers.map((a) => artistLine(a, `${People[a].peak.count} of ${count(M[People[a].peak.month].size, "song")} in ${at(People[a].peak.month)}`)), "No artist has had three songs in one playlist."),
        so && group("Always the bridesmaid", rec.bridesmaids.map((a) => artistLine(a, `${count(People[a].months.length, "month")}, ${count(People[a].songs.length, "song")}, never song of the month`)), "Every artist you kept has won."),
        group("Longest artist streaks", rec.streaks.map((a) => artistLine(a, run(People[a].streak))), "No artist has appeared two months in a row.")));

    // --- a picture for each year
    const canvas = h("canvas", { width: 1080, height: 1350, role: "img" });
    const which = h("div", { cls: "row", role: "group", "aria-label": "Year" }, d.years.map((y) => h("button", { cls: "button", "data-y": y.year, onclick: () => showYear(y) }, y.year)));
    let shown;
    function showYear(y) {
      shown = y;
      which.querySelectorAll("button").forEach((b) => { const on = b.dataset.y === y.year; b.classList.toggle("main", on); b.setAttribute("aria-pressed", on); });
      canvas.setAttribute("aria-label", `Recap of ${y.year}: ${count(y.songs, "song")}, top artist ${y.artist}, most kept song ${S[y.song].title}`);
      drawYear(canvas, y, S, M);
      // Draw again once the typeface is ready.
      Promise.all(["800 expanded 90px Archivo", "700 condensed 30px Archivo", "500 30px Archivo"].map((f) => document.fonts.load(f))).then(() => shown === y && drawYear(canvas, y, S, M), () => {});
    }
    showYear(d.years[d.years.length - 1]);
    const cards = block("Year recap cards", "A picture of each year to save or share.", h("div", { cls: "tools" }, which), h("div", { cls: "card" }, canvas),
      h("div", { cls: "tools" }, h("button", { cls: "button main", onclick: () => canvas.toBlob((b) => save(`almanac-${shown.year}.png`, b, "image/png")) }, "Save image")));

    // --- every song
    const keys = Object.keys(S).sort((a, b) => S[b].count - S[a].count || S[a].title.localeCompare(S[b].title));
    const body = h("tbody"), found = h("p", { cls: "soft" });
    const search = h("input", { type: "search", placeholder: "Song or artist", "aria-label": "Search songs", oninput: () => fill() });
    function fill() {
      const q = search.value.trim().toLowerCase();
      const hits = keys.filter((k) => !q || `${S[k].title} ${S[k].artist}`.toLowerCase().includes(q));
      found.textContent = hits.length > 50 ? `Showing 50 of ${hits.length}. Search to narrow it down.` : hits.length ? count(hits.length, "song") : "No songs match. Try fewer letters.";
      body.replaceChildren(...hits.slice(0, 50).map((k) => { const s = S[k]; return h("tr", {},
        h("td", {}, h("button", { cls: "link", ...pick(k) }, s.title)), h("td", {}, person(artistOf(k))), h("td", {}, short(M[s.months[0]].month)), h("td", {}, short(M[s.months[s.months.length - 1]].month)),
        h("td", { cls: "num" }, s.count), h("td", { cls: "num" }, s.streak.length), so && h("td", { cls: "num" }, s.wins.length)); }));
    }
    fill();
    const cell = (v) => { const t = String(v); return `"${(/^[=+\-@\t]/.test(t) ? "'" + t : t).replace(/"/g, '""')}"`; };
    const csv = () => {
      const rows = [["Song", "Artist", "First month", "Last month", "Months", "Longest streak", "Song of the month wins", "All months"], ...keys.map((k) => { const s = S[k], m = s.months.map((i) => M[i].month); return [s.title, s.artist, m[0], m[m.length - 1], s.count, s.streak.length, s.wins.length, m.join(" ")]; })];
      save("songs.csv", "\ufeff" + rows.map((r) => r.map(cell).join(",")).join("\r\n"), "text/csv");
    };
    const every = block("Every song", null, h("div", { cls: "tools" }, search, h("button", { cls: "button", onclick: csv }, "Download as CSV"), found),
      h("div", { cls: "scroll" }, h("table", { cls: "data" }, h("thead", {}, h("tr", {}, ["Song", "Artist", "First month", "Last month"].map((t) => h("th", {}, t)), h("th", { cls: "num" }, "Months"), h("th", { cls: "num" }, "Longest streak"), so && h("th", { cls: "num" }, "Wins"))), body)));

    const notes = h("details", {}, h("summary", {}, "How things are counted"), h("ul", {},
      h("li", {}, "A song counts once per month. Remasters, deluxe versions and radio edits count as the same song. Live versions, remixes and re-recordings don\u2019t."),
      so && h("li", {}, "A song of the month added by hand counts as part of that month, even if it isn\u2019t in the playlist."),
      h("li", {}, sum.gaps_break_streaks ? "A month with no playlist ends a streak." : "A month with no playlist doesn\u2019t end a streak."),
      h("li", {}, `Winter is ${sum.hemisphere === "south" ? "June to August" : "December to February, with December counted toward the following year"}.`),
      h("li", {}, "Season rank is the share of that season\u2019s years a song appeared in, minus the share of all other seasons it appeared in. It has to come back in at least two different years."),
      h("li", {}, "Two months are as alike as the share of their combined songs that they have in common."),
      (genres || ages) && h("li", {}, "A song\u2019s release date is the earliest one found. Without a MusicBrainz lookup it is the date of the album you added it from, so remasters can look newer than they are."),
      genres && h("li", {}, "A calendar month\u2019s genre has to have won at least twice. Genres come from MusicBrainz, where volunteers vote on them."),
      h("li", {}, "Eras group months by shared artists. They are only shown if the split scores higher than 40 random shufflings of your months.")));

    const parts = [head, wall, thisMonth,
      block("Most months", "Each tick is a month, colored by season. Taller ticks are months it was song of the month.".slice(0, so ? undefined : 45), board, more),
      block("Streaks and comebacks", null, records), sotm, genres, ages, so && extra, seasons, eras, artists, mixed, together, months, similar, years, cards, every, notes,
      h("footer", {}, h("p", {}, "Made with Mixtape Almanac. Not affiliated with Spotify."))].filter(Boolean);
    // The menu lists whatever sections this report has.
    const menu = h("nav", { cls: "menu", "aria-label": "Sections" }, parts.filter((x) => x.id).map((x) => h("a", { href: `#${x.id}` }, x.querySelector("h2").textContent)));
    parts.splice(2, 0, menu);
    root.replaceChildren(...parts);
    trace(d.leaderboard[0]);
  }

  // Draws one year as a 1080 by 1350 picture. Colors are fixed so that it looks the same wherever it is shared.
  function drawYear(canvas, y, S, M) {
    const g = canvas.getContext("2d"), ink = "#2b1b3d", soft = "#6b5f78", edge = 60, wide = 1080 - 2 * edge;
    const fill = { winter: ["#2467d1", "#fff"], spring: ["#00a489", "#1c1029"], summer: ["#f0a000", "#1c1029"], autumn: ["#d4402f", "#fff"] };
    const face = (weight, width, size) => { g.font = `${weight} ${width} ${size}px Archivo, "Helvetica Neue", Arial, sans-serif`; };
    const clip = (text, max) => {
      if (g.measureText(text).width <= max) return text;
      const chars = [...text];
      while (chars.length && g.measureText(chars.join("").trimEnd() + "\u2026").width > max) chars.pop();
      return chars.join("").trimEnd() + "\u2026";
    };
    const wrap = (text, max, lines) => { // break at spaces, or inside a word when the word alone is too wide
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
    g.fillStyle = "#fff"; g.fillRect(0, 0, 1080, 1350);
    g.textBaseline = "alphabetic"; g.fillStyle = ink;
    face(800, "expanded", 190); g.fillText(y.year, edge - 8, 205);
    face(500, "normal", 32); g.textAlign = "right"; g.fillStyle = soft;
    [count(y.months, "playlist"), count(y.songs, "song"), `${y.discovered.toLocaleString("en-US")} new to me`].forEach((t, i) => g.fillText(t, 1080 - edge, 116 + i * 44));
    g.textAlign = "left";
    const gap = 4, w = (wide - gap * 3) / 4, tall = 232, top = 256, byMonth = new Map(y.at.map((i) => [+M[i].month.slice(5), i]));
    for (let m = 1; m <= 12; m++) {
      const x = edge + ((m - 1) % 4) * (w + gap), at = top + Math.floor((m - 1) / 4) * (tall + gap), i = byMonth.get(m);
      if (i === undefined) { g.strokeStyle = "#dcd7e2"; g.lineWidth = 2; g.strokeRect(x + 1, at + 1, w - 2, tall - 2); }
      else { g.fillStyle = fill[M[i].season][0]; g.fillRect(x, at, w, tall); }
      g.fillStyle = i === undefined ? soft : fill[M[i].season][1];
      face(500, "condensed", 25); g.fillText(MONTHS[m - 1], x + 16, at + 36);
      if (i === undefined) continue;
      const s = M[i].sotm && S[M[i].sotm];
      face(700, "condensed", 34);
      const lines = wrap(s ? s.title : count(M[i].size, "song"), w - 30, 3);
      lines.forEach((l, n) => g.fillText(l, x + 16, at + 80 + n * 37));
      face(500, "condensed", 26); if (s) g.fillText(clip(s.artist, w - 30), x + 16, at + 80 + lines.length * 37);
    }
    const facts = [["Top artist", y.artist, `${y.artist_months} of ${count(y.months, "month")}`], ["Most kept song", S[y.song].title, `${S[y.song].artist}, ${count(y.song_months, "month")}`]];
    if (y.varied !== null) facts.push(["Most varied month", MONTHS[+M[y.varied].month.slice(5) - 1], `${count(M[y.varied].artists, "artist")} in ${count(M[y.varied].size, "song")}`]);
    const each = (wide - 30 * (facts.length - 1)) / facts.length;
    facts.forEach(([label, big, small], n) => {
      const x = edge + n * (each + 30);
      g.fillStyle = ink; g.fillRect(x, 1012, each, 6);
      g.fillStyle = soft; face(500, "normal", 26); g.fillText(label, x, 1058);
      g.fillStyle = ink; face(750, "normal", 38);
      const lines = wrap(big, each, 2); lines.forEach((l, k) => g.fillText(l, x, 1106 + k * 43));
      g.fillStyle = soft; face(500, "normal", 26); wrap(small, each, 2).forEach((l, k) => g.fillText(l, x, 1106 + lines.length * 43 + k * 32));
    });
    face(750, "expanded", 26); g.fillStyle = ink; g.fillText("Mixtape Almanac", edge, 1306);
  }

  function save(name, content, type) {
    const a = h("a", { href: URL.createObjectURL(new Blob([content], { type })), download: name });
    document.body.append(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 10000);
  }

  window.Almanac = { render, save, h, count, MONTHS };
})();
