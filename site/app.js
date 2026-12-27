const $ = (s) => document.querySelector(s),
  main = $("main"),
  season = $("#season");
const esc = (s) =>
  String(s)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
const pct = (p) => (p == null ? "—" : (p * 100).toFixed(1) + "%");
const day = (d, full = true) =>
  new Date(d + "T12:00:00").toLocaleDateString("en-US", {
    month: "short",
    day: "numeric",
    year: full ? "numeric" : undefined,
  });
const num = (x) => x.toFixed(1),
  sign = (x) => (x > 0 ? "+" : "") + num(x);
const boardState = {};
const cache = {},
  link = (page, id = "") => "#" + page + "/" + Y + "/" + id;
let D,
  T,
  G,
  R,
  Y,
  rev = 0;
const named = (t) => esc(T[t][0]);
const alphabetical = () =>
  [...R].sort((a, b) => T[a][0].localeCompare(T[b][0]));
const search = (t, q) =>
  T[t].slice(0, 2).join(" ").toLowerCase().includes(q.trim().toLowerCase());
const findBox =
  '<input type="search" placeholder="Find a team" aria-label="Find a team" autocomplete="off">';
const icon = (d) =>
  `<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${d}"/></svg>`;
const arrow = icon("M4 12h16m-7-7 7 7-7 7");
const crest = (t, lazy = true) =>
  `<img alt="" decoding="async" ${lazy ? 'loading="lazy"' : ""} src="${window.offlineLogos?.[t] || "logos/" + t + ".png"}">`;
document.addEventListener(
  "error",
  (e) => {
    if (e.target.matches?.("main img")) {
      e.target.onerror = null;
      e.target.replaceWith(
        Object.assign(document.createElement("span"), {
          className: "fallback",
          textContent: "●",
        }),
      );
    }
  },
  true,
);
const team = (t) =>
  `<a class="team" href="${link("team", t)}">${crest(t)}${named(t)}</a>`;
const palette = {
  356: ["ff6014", "12284b"],
  248: ["c8102e", "ffffff"],
  150: ["0039c4", "ffffff"],
  238: ["151310", "e2bd7b"],
  26: ["1167ae", "ffcd21"],
  130: ["00274c", "ffcb05"],
  12: ["ab0520", "ffffff"],
  57: ["002b88", "ff8d43"],
};
function paint(t) {
  const [c, trim] = palette[t] || [
    /^[0-9a-f]{6}$/i.test(T[t][2]) ? T[t][2] : "301942",
  ];
  const lum = c.match(/../g).reduce((sum, h, i) => {
    let x = parseInt(h, 16) / 255;
    return (
      sum +
      [0.2126, 0.7152, 0.0722][i] *
        (x <= 0.04045 ? x / 12.92 : ((x + 0.055) / 1.055) ** 2.4)
    );
  }, 0);
  const ink = lum > 0.18 ? "110818" : t == 238 ? "f6d393" : "ffffff";
  return `data-id="${t}" style="--c:#${c};--s:#${trim || ink};--ink:#${ink};--edge:#${lum > 0.55 ? "301942" : "fffdf6"}"`;
}
function table(head, rows) {
  return (
    '<div class="scroll"><table><thead><tr>' +
    head.map((s) => '<th scope="col">' + s + "</th>").join("") +
    "</tr></thead><tbody>" +
    rows
      .map(
        (row) =>
          "<tr>" + row.map((c) => "<td>" + c + "</td>").join("") + "</tr>",
      )
      .join("") +
    "</tbody></table></div>"
  );
}
function stats(rows) {
  return (
    '<div class="stats">' +
    rows.map(([k, v]) => `<div><small>${k}</small><b>${v}</b></div>`).join("") +
    "</div>"
  );
}
function scoreLabel(g) {
  const r = g[10];
  if (!r) return "";
  if (r.final) return "Final";
  const phase = r.period <= 2 ? r.period + "H" : "OT" + (r.period - 2);
  const stale = Date.now() - Date.parse(r.at) >= 30 * 60 * 1000;
  return (stale ? "Last score" : "Live") + " · " + phase + " " + esc(r.clock);
}
function overlay(games, feed) {
  return games.map((g) => {
    const r = feed[g[1]];
    if (!r || g[5] != null || !g.slice(0, 5).every((v, j) => v === r.key[j]))
      return g;
    const row = g.slice();
    if (r.final) [row[5], row[6]] = r.score;
    row[10] = r;
    return row;
  });
}
const state = (g) =>
  scoreLabel(g) ||
  (g[5] != null
    ? "Final"
    : g[8]
      ? "Locked"
      : g[7] == null
        ? "Scheduled"
        : "Projection");
function game(g, withDate = true) {
  const [d, id, h, a, v, x, z, p, stamp] = g;
  const final = x != null,
    q = p == null ? null : 1 - p;
  const line = [
    withDate ? day(d, false) : "",
    state(g),
    !v ? "Neutral" : "",
    final && p != null ? (stamp ? "Locked" : "Replay") : "",
  ]
    .filter(Boolean)
    .join(" · ");
  return `<article class="game" data-state="${stamp ? "locked" : final ? "replay" : "future"}"><a class="detail" href="${link("game", id)}" aria-label="${named(a)} ${v ? "at" : "vs"} ${named(h)}, ${day(d)}"><small>${line}${arrow}</small></a>
 ${[
   [a, g[10]?.score[1] ?? z, q],
   [h, g[10]?.score[0] ?? x, p],
 ]
   .map(
     ([t, s, ch]) =>
       `<div class="side">${team(t)}${final ? '<span class="chance">' + pct(ch) + "</span>" : ""}<strong class="${final && s < Math.max(x, z) ? "lost" : ""}">${s ?? pct(ch)}</strong></div>`,
   )
   .join("")}
 ${!final && !g[10] && p != null ? `<div class="meter"><i style="width:${100 * q}%"></i></div>` : ""}</article>`;
}
const cards = (list, dates = true) =>
  '<div class="cards">' + list.map((g) => game(g, dates)).join("") + "</div>";
function rank() {
  const next = G.find((g) => g[5] == null),
    date = next?.[0] || D.through;
  const slate = G.filter((g) => g[0] === date).sort(
    (a, b) => T[b[2]][8] + T[b[3]][8] - T[a[2]][8] - T[a[3]][8],
  );
  const banners = R.slice(0, 5)
    .map(
      (t, i) =>
        `<a class="hanger" href="${link("team", t)}" aria-label="Rank ${i + 1}, ${named(t)}"><div class="flag" ${paint(t)}><em>0${i + 1}</em>${crest(t, false)}<b class="${T[t][0].length > 12 ? "long" : ""}">${named(t)}</b><span>${sign(T[t][8])}</span></div></a>`,
    )
    .join("");
  main.innerHTML = `<div class="flags">${banners}</div>
 <section class="board"><div class="tools"><h1>Rankings</h1>${findBox}<select id="sort" aria-label="Sort by"><option value="8">Net efficiency</option><option value="3">Offense</option><option value="4">Defense</option><option value="7">Pace</option></select></div>
 <div class="asof"><span id="count"></span> · Through ${day(D.through)}</div><div id="board"></div></section>
 <aside><h2><a href="${link("scores", date)}">${next ? "Up next" : "Finals"} · ${day(date, false)}${arrow}</a></h2>${slate
   .slice(0, 4)
   .map((g) => game(g, false))
   .join("")}</aside>`;
  function render() {
    const k = +$("#sort").value;
    const rows = R.filter((t) => search(t, $("input").value)).sort(
      (a, b) => (T[b][k] - T[a][k]) * (k == 4 ? -1 : 1),
    );
    $("#count").textContent =
      rows.length + (rows.length === 1 ? " team" : " teams");
    $("#board").innerHTML = rows.length
      ? table(
          ["#", "Team", "W–L", "Net", "Off", "Def", "Pace"],
          rows.map((t) => {
            let [, , , o, d, w, l, pace, s] = T[t];
            return [
              R.indexOf(t) + 1,
              team(t),
              w + "–" + l,
              sign(s),
              num(o),
              num(d),
              num(pace),
            ];
          }),
        )
      : "<p>No matching teams</p>";
    main.dataset.sort = k;
  }
  const saved = boardState[Y];
  if (saved) {
    $("input").value = saved.q;
    $("#sort").value = saved.sort;
  }
  $("input").oninput = $("#sort").onchange = render;
  render();
  if (saved && $("#board .scroll")) $("#board .scroll").scrollTop = saved.pos;
}
function teams() {
  main.innerHTML =
    '<h1>Teams</h1><div class="controls">' +
    findBox +
    '</div><div class="directory"></div>';
  const list = alphabetical();
  function draw() {
    $(".directory").innerHTML =
      list
        .filter((t) => search(t, $("input").value))
        .map(
          (t) =>
            `<a class="team" ${paint(t)} href="${link("team", t)}">${crest(t)}${named(t)}<small>#${R.indexOf(t) + 1}</small></a>`,
        )
        .join("") || "<p>No matching teams</p>";
  }
  $("input").oninput = draw;
  draw();
}
function scores(id) {
  const dates = [...new Set(G.map((g) => g[0]))],
    key = dates.includes(id)
      ? id
      : G.find((g) => g[5] == null)?.[0] || dates.at(-1);
  const i = dates.indexOf(key);
  main.innerHTML = `<h1>Schedule</h1><div class="controls"><button aria-label="Previous game day" ${i ? "" : "disabled"}>${icon("M15 5l-7 7 7 7")}</button>
 <select aria-label="Game date">${dates.map((d) => `<option value="${d}" ${key === d ? "selected" : ""}>${day(d)}</option>`).join("")}</select>
 <button aria-label="Next game day" ${i + 1 === dates.length ? "disabled" : ""}>${icon("M9 5l7 7-7 7")}</button>${findBox}</div><div id="results"></div>`;
  const go = (d) => (location.hash = link("scores", d));
  $("main select").onchange = (e) => go(e.target.value);
  main
    .querySelectorAll("button")
    .forEach((b, j) => (b.onclick = () => go(dates[i + 2 * j - 1])));
  function draw() {
    const q = $("input").value.trim();
    $("main select").disabled = !!q;
    main
      .querySelectorAll("button")
      .forEach((b, j) => (b.disabled = !!q || !dates[i + 2 * j - 1]));
    const list = G.filter((g) =>
      q ? search(g[2], q) || search(g[3], q) : g[0] === key,
    );
    $("#results").innerHTML = list.length
      ? (q ? "<h2>All dates</h2>" : "") + cards(list, !!q)
      : "<p>No games</p>";
  }
  $("input").oninput = draw;
  draw();
}
function report(id) {
  const [, , , o, d, w, l, pace, s] = T[id],
    r = R.indexOf(id) + 1;
  const gs = G.filter((g) => g[2] == id || g[3] == id),
    done = gs.filter((g) => g[5] != null).reverse(),
    up = gs.filter((g) => g[5] == null);
  const reportKey = Y + "/" + id;
  function fixtures(list, final) {
    if (!list.length) return "";
    const title = final ? "Results" : "Upcoming";
    const key = reportKey + "/" + title;
    const rows = list.map((g) => {
      const [d, i, h, a, v, x, z, p] = g,
        home = h == id,
        opp = home ? a : h;
      const [us, them] = home ? [x, z] : [z, x];
      const value =
        g[10] && !final
          ? "◷ " +
            (home ? g[10].score : g[10].score.slice().reverse()).join("–")
          : final
            ? `<span class="outcome ${us > them ? "win" : "loss"}">${us > them ? "W" : "L"}</span> ${us}–${them}`
            : p == null
              ? "—"
              : pct(home ? p : 1 - p);
      return `<a class="fixture" href="${link("game", i)}"><time datetime="${d}">${day(d, false)}</time><small>${!v ? "N" : home ? "vs" : "@"}</small>${crest(opp)}<b>${named(opp)}</b><strong>${value}</strong>${arrow}</a>`;
    });
    return `<section class="fixtures"><h2>${title}<small>${final ? "Score" : "Win %"}</small></h2>${rows.slice(0, 3).join("")}${list.length > 3 ? `<details data-list="${key}" ${openLists.has(key) ? "open" : ""}><summary><span>${final ? "All results" : "All upcoming games"} (${list.length})</span><span>Show less</span></summary>${rows.slice(3).join("")}</details>` : ""}</section>`;
  }
  main.innerHTML = `<div class="dossier">
  <div class="hero" ${paint(id)}>${crest(id, false)}<h1><small>#${r}</small>${named(id)}</h1><span>${w}–${l}</span></div>
  ${stats([
    ["Net", sign(s)],
    ["Offense", num(o)],
    ["Defense", num(d)],
    ["Pace", num(pace)],
  ])}
  <div class="clubtools"><span>Through ${day(D.through)}</span><a href="${link("trends", id)}">${icon("M3 17l6-6 4 3 8-9M15 5h6v6")} Rank history</a><a href="${link("map", id)}">${icon("M3 3v18h18M8 15h.1M12 8h.1M17 12h.1M20 4h.1")} Offense × defense</a><a class="action" href="${link("compare", id)}">Predict ${arrow}</a></div></div>
  <div class="pair seasonlists">${fixtures(done, true)}${fixtures(up, false)}</div>
  ${profile(
    id,
    done.filter((g) => !g[10]),
  )}`;
  main.querySelectorAll("[data-list]").forEach(
    (el) =>
      (el.ontoggle = () => {
        if (el.open) openLists.add(el.dataset.list);
        else openLists.delete(el.dataset.list);
      }),
  );
}
const openLists = new Set();
function duel(a, h, first, second) {
  return (
    '<div class="duel">' +
    [
      [a, first],
      [h, second],
    ]
      .map(
        ([t, val]) =>
          `<a class="rival" ${paint(t)} href="${link("team", t)}">${crest(t, false)}<b>${named(t)}</b><strong>${val}</strong></a>`,
      )
      .join("") +
    "</div>"
  );
}
let extra;
const panel = (title, html, note = "") =>
  "<section><h2>" +
  title +
  '</h2><div class="paper sheet">' +
  html +
  (note ? "<p class=fine>" + note + "</p>" : "") +
  "</div></section>";
const abbr = (t) => esc(T[t][1]);
const label = (t) =>
  `<a class="team" href="${link("team", t)}">${crest(t)}${abbr(t)}</a>`;
function record(list, t) {
  const wins = list.filter((g) => (g[2] == t) === g[5] > g[6]).length;
  return wins + "–" + (list.length - wins);
}
function profile(id, done) {
  const scores = done.map((g) => (g[2] == id ? [g[5], g[6]] : [g[6], g[5]]));
  const avg = (i) =>
    scores.length
      ? num(scores.reduce((n, r) => n + r[i], 0) / scores.length)
      : "—";
  const boxes = done
    .map((g) => extra.games[g[1]]?.[7][g[2] == id ? 0 : 1])
    .filter(Boolean);
  const sum = (i) => boxes.reduce((n, b) => n + b[i], 0);
  const rate = (i, j) => (sum(j) ? pct(sum(i) / sum(j)) : "—");
  const agg = (i) => {
    let values = boxes.map((b) => b[i]).filter((n) => n != null);
    return values.length
      ? num(values.reduce((a, b) => a + b) / values.length)
      : "—";
  };
  if (!done.length) return "";
  const splits = [
    ["Home", done.filter((g) => g[4] && g[2] == id)],
    ["Away", done.filter((g) => g[4] && g[3] == id)],
    ["Neutral", done.filter((g) => !g[4])],
    ["Last 10", done.slice(0, 10)],
  ];
  return `<div class="pair">${panel(
    "Record",
    table(
      ["Court", "W–L", "For", "Against"],
      splits.map(([k, list]) => [
        k,
        record(list, id),
        ...[0, 1].map((i) =>
          list.length
            ? num(
                list.reduce((s, g) => s + g[g[2] == id ? 5 + i : 6 - i], 0) /
                  list.length,
              )
            : "—",
        ),
      ]),
    ),
  )}
 ${panel(
   "Per game",
   table(
     ["Points", avg(0), "Allowed", avg(1)],
     [
       ["FG", rate(0, 1), "Rebounds", agg(6)],
       ["3PT", rate(2, 3), "Assists", agg(8)],
       ["FT", rate(4, 5), "Turnovers", agg(9)],
       ["Steals", agg(10), "Blocks", agg(11)],
     ],
   ),
 )}</div>`;
}
function meetings(g) {
  const [d, , h, a] = g;
  const list = extra.history
    .concat(G.filter((r) => r[5] != null).map((r) => [Y, ...r.slice(0, 7)]))
    .filter(
      ([, dt, , u, w]) => dt < d && ((h == u && a == w) || (a == u && h == w)),
    )
    .reverse();
  const heading = "<h2>Previous meetings</h2>";
  if (!list.length)
    return (
      '<section class="series vacant">' +
      heading +
      "<span>No meetings since 2021–22</span></section>"
    );
  return `<section class="series">${heading}${list
    .map(([y, date, i, t, b, v, x, z]) => {
      const local = +y >= 2026;
      const href = local
        ? "#game/" + y + "/" + i
        : "https://www.espn.com/mens-college-basketball/game/_/gameId/" + i;
      return `<a class="meeting" href="${href}"><time datetime="${date}">${day(date)}</time><span>${v ? "at " + abbr(t) : "Neutral"}</span><b class="${z > x ? "winner" : ""}">${crest(b)}${abbr(b)} ${z}</b><b class="${x > z ? "winner" : ""}">${crest(t)}${abbr(t)} ${x}</b>${local ? arrow : icon("M5 19L19 5M6 5h13v13")}</a>`;
    })
    .join("")}</section>`;
}
function center(id) {
  const g = G.find((r) => r[1] == id);
  if (!g) throw Error("Missing game");
  const [d, , h, a, v, x, z, p, stamp] = g;
  const [
    time,
    tv,
    venue,
    city,
    event,
    crowd,
    officialPeriods,
    boxes,
    players,
    [H, A],
    projected,
  ] = extra.games[id];
  const periods = g[10]?.final ? g[10].lines : officialPeriods;
  const final = x != null;
  const tip = time
    ? new Date(time).toLocaleTimeString("en-US", {
        hour: "numeric",
        minute: "2-digit",
        timeZone: "America/New_York",
      }) + " ET"
    : "";
  const meta = [
    [tip, "M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0M12 6v6l4 2"],
    [
      [venue, city].filter(Boolean).join(" · "),
      "M20 10q0 5-8 12Q4 15 4 10a8 8 0 1 1 16 0M15 10a3 3 0 1 1-6 0 3 3 0 0 1 6 0",
    ],
    [tv, "M3 5h18v13H3zM8 21h8"],
    [
      crowd ? crowd.toLocaleString("en-US") + " fans" : "",
      "M16 7a4 4 0 1 1-8 0 4 4 0 0 1 8 0M4 21a8 8 0 0 1 16 0",
    ],
  ]
    .filter(([text]) => text)
    .map(([text, path]) => "<span>" + icon(path) + esc(text) + "</span>")
    .join("");
  const line = periods.length
    ? panel(
        "Scoring",
        table(
          [
            "Team",
            "1H",
            "2H",
            ...periods[0].slice(2).map((_, i) => (i ? "OT" + (i + 1) : "OT")),
            "Final",
          ],
          [
            [label(a), ...periods[1], "<b>" + z + "</b>"],
            [label(h), ...periods[0], "<b>" + x + "</b>"],
          ],
        ),
      )
    : "";
  const balance = (name, rows, note, body = "") =>
    panel(name, table(["", label(a), label(h)], rows) + body, note);
  const box = boxes.every(Boolean)
    ? balance(
        "Team stats",
        [
          "FG",
          "3PT",
          "FT",
          ,
          ,
          ,
          "Rebounds",
          "Offensive reb.",
          "Assists",
          "Turnovers",
          "Steals",
          "Blocks",
          "Fouls",
          "In the paint",
          "Fast break",
          "Largest lead",
        ].flatMap((k, i) => {
          if (!k || boxes.every((b) => b[i] == null)) return [];
          return [
            [
              k,
              ...[1, 0].map((j) => {
                const b = boxes[j],
                  n = i * 2;
                return i < 3
                  ? b[n] +
                      "–" +
                      b[n + 1] +
                      (b[n + 1]
                        ? " <small>" + pct(b[n] / b[n + 1]) + "</small>"
                        : "")
                  : (b[i] ?? "—");
              }),
            ],
          ];
        }),
      )
    : "";
  const leaders = players.every((l) => l.length)
    ? panel(
        "Scoring leaders",
        [1, 0]
          .map((i) =>
            table(
              [abbr(i ? a : h), "PTS", "REB", "AST"],
              players[i].map(([name, ...r]) => [esc(name), ...r]),
            ),
          )
          .join(""),
      )
    : "";
  const recent = (t) =>
    G.filter((r) => r[0] < d && r[5] != null && (r[2] == t || r[3] == t)).slice(
      -5,
    );
  const rows = [
    ["Record", ...[A, H].map((s) => s[3] + "–" + s[4])],
    [
      "Last 5",
      ...[a, h].map((t) => {
        const list = recent(t);
        return list.length ? record(list, t) : "—";
      }),
    ],
    ...["Rank", "Offense", "Defense", "Pace¹"].map((k, j) => [
      k,
      ...[A, H].map((s) => (j ? num(s[j === 3 ? 5 : j]) : "#" + s[0])),
    ]),
  ];
  const note = stamp
    ? "Win odds locked · " + new Date(stamp).toUTCString()
    : final
      ? "Historical replay"
      : "Through " + day(D.through);
  const forecast =
    p == null
      ? ""
      : balance(
          "Forecast",
          [
            ["Win", pct(1 - p), pct(p)],
            ["Points", ...projected.map(num)],
            [
              "Margin",
              sign(projected[0] - projected[1]),
              sign(projected[1] - projected[0]),
            ],
          ],
          note,
          `<div class="projection"><div><span>Total points</span><b>${num(projected[0] + projected[1])}</b></div><div><span>Est. possessions</span><b>${num((A[5] + H[5]) / 2)}</b></div></div>`,
        );
  const context = balance(
    final ? "Pregame snapshot" : "Snapshot",
    rows,
    "¹ Pace adjusted toward 69 possessions.",
  );
  const status =
    g[10] && !final
      ? scoreLabel(g)
      : final
        ? "Final" +
          (periods[0]?.length > 2
            ? " · " +
              (periods[0].length === 3 ? "OT" : periods[0].length - 2 + "OT")
            : "")
        : stamp
          ? "Locked"
          : "Matchup";
  main.innerHTML = `<div class="scorebook">
    <div class="gameday"><a href="${link("scores", d)}">← ${day(d)}</a><h1>${status}</h1><div>${v ? abbr(h) + " · Home" : "Neutral court"}</div></div>
    ${event ? '<div class="event">' + esc(event) + "</div>" : ""}
    ${duel(a, h, g[10]?.score[1] ?? z ?? pct(p == null ? null : 1 - p), g[10]?.score[0] ?? x ?? pct(p))}
    <div class="ticket"><div>${meta}${g[10] ? "<span>Score · " + new Date(g[10].at).toLocaleString("en-US", { timeZone: "America/New_York", month: "short", day: "numeric", hour: "numeric", minute: "2-digit" }) + " ET</span>" : ""}</div><div><a href="https://www.espn.com/mens-college-basketball/game/_/gameId/${g[1]}">ESPN ↗</a><a class="action" href="${link("compare", a + "_" + h + "_" + v)}">Simulate ${arrow}</a></div></div></div>
    ${line}
    ${final ? '<div class="pair">' + box + leaders + "</div>" : ""}
    <div class="pair">${forecast}${context}</div>${meetings(g)}`;
}

function trends(id = "", mapMode = false) {
  let selected = [...new Set(id.split("_").filter((t) => R.includes(t)))].slice(
    0,
    4,
  );
  if (!selected.length) selected = R.slice(0, mapMode ? 1 : 3);
  if (mapMode) selected = selected.slice(0, 1);
  const colors = ["#4c277b", "#c13727", "#00786e", "#a86b00"];
  const weeks = extra?.weeks || [];
  let week = weeks.length - 1;
  main.innerHTML = `<h1>${mapMode ? "Offense × defense" : "Rank trends"}</h1>
 <div class="controls"><a class="action" id="switchChart"></a><input id="lookup" type="search" autocomplete="off" aria-label="Find team" list="schools" placeholder="${mapMode ? "Find team" : "Compare teams"}"><datalist id="schools">${alphabetical()
   .map((t) => '<option value="' + named(t) + '"></option>')
   .join("")}</datalist>
 ${mapMode ? '<select id="limit" aria-label="Rank range"><option value="400">All teams</option><option value="100">Top 100</option><option value="25">Top 25</option></select>' : ""}
 <button id="reset">Reset</button></div>
 <div class="paper sheet"><div id="legend"></div><div id="plot"></div><div id="cursor"></div></div>
 <div id="numbers"></div>`;
  const lookup = $("#lookup");
  function choose(t) {
    if (!t) return;
    if (mapMode) {
      selected = [t];
      if (R.indexOf(t) >= +$("#limit").value) $("#limit").value = "400";
    } else if (!selected.includes(t)) selected = [...selected.slice(0, 3), t];
    lookup.value = "";
    draw();
  }
  const exact = () =>
    R.find((t) => T[t][0].toLowerCase() === lookup.value.trim().toLowerCase());
  lookup.onchange = () => choose(exact());
  lookup.oninput = (e) => {
    if (!e.inputType || e.inputType === "insertReplacementText")
      choose(exact());
  };
  lookup.onkeydown = (e) => {
    if (e.key === "Enter" && lookup.value.trim())
      choose(exact() || R.find((t) => search(t, lookup.value)));
  };
  if (mapMode)
    $("#limit").onchange = () => {
      if (R.indexOf(selected[0]) >= +$("#limit").value) selected = [R[0]];
      draw();
    };
  $("#reset").onclick = () => {
    selected = R.slice(0, mapMode ? 1 : 3);
    week = weeks.length - 1;
    lookup.value = "";
    if (mapMode) $("#limit").value = "400";
    draw();
  };
  function draw() {
    const ids = selected.join("_");
    history.replaceState(null, "", link(mapMode ? "map" : "trends", ids));
    const swap = $("#switchChart");
    swap.href = link(mapMode ? "trends" : "map", ids);
    swap.innerHTML = (mapMode ? "Rank trends" : "Offense × defense") + arrow;
    const plot = $("#plot"),
      w = Math.max(230, plot.clientWidth),
      h = w < 500 ? 290 : 360,
      L = 38,
      B = h - 36,
      W = w - 54,
      H = B - 22;
    const text = (x, y, s, a = "middle") =>
      `<text x="${x}" y="${y}" text-anchor="${a}">${s}</text>`;
    const line = (x, y, u, v, c = "#ded4c3") =>
      `<path stroke="${c}" d="M${x} ${y}L${u} ${v}"/>`;
    const dot = (x, y, r, c) =>
      `<circle cx="${x}" cy="${y}" r="${r}" fill="${c}"/>`;
    let svg = "";
    const rank = (i, t) => weeks[i][1].indexOf(+t) + 1;
    const x = (i) => L + (W * i) / Math.max(1, weeks.length - 1);
    const ticks = w < 500 ? 3 : 6;
    const selection = $("#legend");
    function legend() {
      selection.innerHTML = selected
        .map(
          (t, j) =>
            `<div style="--series:${colors[j]}">${team(t)}<b>#${mapMode ? R.indexOf(t) + 1 : rank(week, t)}</b>${!mapMode && selected.length > 1 ? '<button aria-label="Remove ' + named(t) + '" data-drop="' + t + '">×</button>' : ""}</div>`,
        )
        .join("");
      selection.querySelectorAll("button").forEach(
        (b) =>
          (b.onclick = () => {
            selected = selected.filter((t) => t != b.dataset.drop);
            draw();
          }),
      );
    }
    legend();
    if (mapMode) {
      const list = R.slice(0, +$("#limit").value);
      const bounds = (j) => {
        let vals = list.map((t) => T[t][j]);
        return [
          Math.floor(Math.min(...vals)) - 1,
          Math.ceil(Math.max(...vals)) + 1,
        ];
      };
      const [xmin, xmax] = bounds(3),
        [ymin, ymax] = bounds(4);
      const px = (t) => L + (W * (T[t][3] - xmin)) / (xmax - xmin),
        py = (t) => 22 + (H * (T[t][4] - ymin)) / (ymax - ymin);
      for (let i = 0; i <= ticks; i++) {
        let u = L + (W * i) / ticks,
          v = 22 + (H * i) / ticks;
        svg +=
          line(u, 22, u, B) +
          line(L, v, L + W, v) +
          text(u, B + 17, Math.round(xmin + (i * (xmax - xmin)) / ticks)) +
          text(
            L - 6,
            v + 4,
            Math.round(ymin + (i * (ymax - ymin)) / ticks),
            "end",
          );
      }
      svg +=
        text(L, 13, "↑ Defense", "start") +
        text(L + W, h - 2, "Offense →", "end");
      const t = selected[0];
      const mean = (j) => R.reduce((sum, k) => sum + T[k][j], 0) / R.length;
      const cx = L + (W * (mean(3) - xmin)) / (xmax - xmin),
        cy = 22 + (H * (mean(4) - ymin)) / (ymax - ymin);
      if (cx > L && cx < L + W) svg += line(cx, 22, cx, B, "#a78c60");
      if (cy > 22 && cy < B) svg += line(L, cy, L + W, cy, "#a78c60");
      svg +=
        list
          .map((k) => dot(px(k), py(k), list.length > 100 ? 3 : 5, "#462e658c"))
          .join("") +
        dot(px(t), py(t), 10, colors[0]) +
        dot(px(t), py(t), 6, "#ffde73") +
        '<circle id="hoverDot" visibility="hidden" r="7" stroke="#c13727" fill="none" stroke-width="2"/>';
      const nearest = (e) => {
        const rect = plot.getBoundingClientRect();
        const dist = (k) =>
          Math.hypot(
            px(k) - e.clientX + rect.left,
            py(k) - e.clientY + rect.top,
          );
        return list.reduce((a, b) => (dist(a) < dist(b) ? a : b));
      };
      const read = (t) => {
        $("#cursor").innerHTML =
          `<b>${named(t)}</b> · OFF ${num(T[t][3])} · DEF ${num(T[t][4])}`;
      };
      read(t);
      plot.onpointermove = (e) => {
        if (e.pointerType === "mouse") {
          const k = nearest(e),
            mark = $("#hoverDot");
          read(k);
          mark.setAttribute("cx", px(k));
          mark.setAttribute("cy", py(k));
          mark.setAttribute("visibility", "visible");
        }
      };
      plot.onpointerleave = () => {
        read(t);
        $("#hoverDot").setAttribute("visibility", "hidden");
      };
      plot.onclick = (e) => choose(nearest(e));
      $("#numbers").innerHTML =
        stats([
          ["Offense", num(T[t][3])],
          ["Defense", num(T[t][4])],
          ["Net", sign(T[t][8])],
          ["Pace", num(T[t][7])],
        ]) +
        '<div class="actions">Through ' +
        day(D.through) +
        '<a class="action" href="' +
        link("team", t) +
        '">Team report ' +
        arrow +
        "</a></div>";
    } else {
      const max = Math.max(
        6,
        ...weeks.flatMap((_, i) => selected.map((t) => rank(i, t))),
      );
      const step = Math.ceil((max - 1) / 5),
        y = (n) => 22 + (H * (n - 1)) / (5 * step);
      for (let j = 0; j <= 5; j++) {
        const n = j * step + 1;
        svg += line(L, y(n), L + W, y(n)) + text(L - 6, y(n) + 4, n, "end");
      }
      const take = Math.max(1, Math.ceil((weeks.length - 1) / ticks));
      weeks.forEach(([d], i) => {
        if ((weeks.length - 1 - i) % take === 0)
          svg += text(
            x(i),
            B + 22,
            day(d, false),
            i === weeks.length - 1 ? "end" : "middle",
          );
      });
      svg +=
        '<path id="marker" stroke="#8e7330" stroke-dasharray="4 3" d="M0 15V' +
        B +
        '"/>';
      selected.forEach((t, j) => {
        svg +=
          '<polyline fill="none" stroke="' +
          colors[j] +
          '" stroke-width="3" points="' +
          weeks.map((_, i) => x(i) + "," + y(rank(i, t))).join(" ") +
          '"/>' +
          weeks.map((_, i) => dot(x(i), y(rank(i, t)), 4, colors[j])).join("");
      });
      $("#cursor").innerHTML =
        '<span></span><input type="range" min="0" max="' +
        (weeks.length - 1) +
        '" value="' +
        week +
        '" aria-label="Week">';
      const setWeek = (i) => {
        week = i;
        $("#cursor input").value = i;
        $("#cursor span").textContent = day(weeks[i][0]);
        $("#marker").setAttribute("transform", "translate(" + x(i) + " 0)");
        selection
          .querySelectorAll("b")
          .forEach((b, j) => (b.textContent = "#" + rank(i, selected[j])));
      };
      $("#cursor input").oninput = (e) => setWeek(+e.target.value);
      plot.onclick = (e) =>
        setWeek(
          Math.max(
            0,
            Math.min(
              weeks.length - 1,
              Math.round(
                ((e.clientX - plot.getBoundingClientRect().left - L) / W) *
                  (weeks.length - 1),
              ),
            ),
          ),
        );
      $("#numbers").innerHTML = panel(
        "Weekly ranks",
        table(
          ["Through", ...selected.map(abbr)],
          weeks
            .map(([d], i) => [
              day(d, false),
              ...selected.map((t) => {
                let delta = i ? rank(i - 1, t) - rank(i, t) : 0;
                return (
                  rank(i, t) +
                  (delta
                    ? '<small class="' +
                      (delta > 0 ? "up" : "down") +
                      '">' +
                      (delta > 0 ? " ↑" : " ↓") +
                      Math.abs(delta) +
                      "</small>"
                    : "")
                );
              }),
            ])
            .reverse(),
        ),
      );
      plot.sync = () => setWeek(week);
    }
    plot.innerHTML = `<svg role="img" aria-label="${mapMode ? "Adjusted offense and defense" : "Weekly rankings"}" width="100%" height="${h}">${svg}</svg>`;
    plot.sync?.();
  }
  draw();
  const watch = new ResizeObserver(() => {
    if (
      !main.contains(lookup) ||
      !location.hash.startsWith(mapMode ? "#map" : "#trends")
    )
      watch.disconnect();
    else draw();
  });
  watch.observe($("#plot"));
}

function compare(id = "") {
  const [one, two, venue] = id.split("_"),
    a = Object.hasOwn(T, one) ? one : R[0],
    b = Object.hasOwn(T, two) ? two : R.find((t) => t != a);
  const list = alphabetical();
  const options = (t) =>
    list
      .map(
        (k) =>
          `<option value="${k}" ${k === t ? "selected" : ""}>${named(k)}</option>`,
      )
      .join("");
  main.innerHTML = `<h1>Predict</h1><div class="controls"><select aria-label="First team">${options(a)}</select><button aria-label="Swap teams">${icon("M3 8h18l-5-5M21 16H3l5 5")}</button><select aria-label="Second team">${options(b)}</select><select aria-label="Venue"><option value="0">Neutral</option><option value="-1">First at home</option><option value="1">Second at home</option></select></div><div id="result"></div>`;
  const [first, second, court] = main.querySelectorAll("select");
  if (["-1", "0", "1"].includes(venue)) court.value = venue;
  function draw() {
    const [a, b, v] = [first.value, second.value, court.value],
      [home, k] = D.weights;
    history.replaceState(null, "", link("compare", [a, b, v].join("_")));
    const p = 1 / (1 + Math.exp(-home * v - k * (T[b][8] - T[a][8])));
    const [base, off, def, courtBonus, speed] = cache.points.weights;
    const tempo = (t) =>
      ((T[t][7] - 69) * (T[t][5] + T[t][6])) / (T[t][5] + T[t][6] + 5);
    const project = (t, u, edge) =>
      num(
        base +
          off * (T[t][3] - 104) +
          def * (T[u][4] - 104) +
          courtBonus * edge +
          speed * (tempo(t) + tempo(u)),
      );
    $("#result").innerHTML =
      a === b
        ? "<p>Choose different teams</p>"
        : duel(a, b, pct(1 - p), pct(p)) +
          `<div class="paper">${table(
            ["Team", "Pts", "Net", "Off", "Def", "Pace"],
            [a, b].map((t) => [
              team(t),
              project(t, t === a ? b : a, t === a ? -v : +v),
              sign(T[t][8]),
              ...[3, 4, 7].map((j) => num(T[t][j])),
            ]),
          )}</div><div class="actions">Simulation · ${day(D.through)}</div>`;
  }
  $("main button").onclick = () => {
    [first.value, second.value] = [second.value, first.value];
    court.value = String(-Number(court.value));
    draw();
  };
  first.onchange = second.onchange = court.onchange = draw;
  draw();
}
async function model() {
  const [d, selection, rotation, points, experiment] = await Promise.all(
    [
      "audit.json",
      "selection.json",
      "rotation.json",
      "points.json",
      "experiment.json",
    ].map(async (path) => (await fetch(path)).json()),
  );
  if (main.className !== "model") return;
  const metrics = (obj) =>
    '<div class="metrics">' +
    table(
      ["Model / year", "Games", "Log loss", "Brier", "Accuracy"],
      Object.entries(obj).map(([n, [count, ll, br, acc]]) => [
        esc(n),
        count,
        ll.toFixed(4),
        br.toFixed(4),
        pct(acc),
      ]),
    ) +
    "</div>";
  const [total, ll, , acc] = d.years[2026];
  main.innerHTML = `<h1>Model</h1>
 ${stats([
   ["Test season", "2025–26"],
   ["Games", total.toLocaleString("en-US")],
   ["Accuracy", pct(acc)],
   ["Log loss", ll.toFixed(4)],
 ])}
 <h2>Calibration <small>Forecast → Wins</small></h2><div class="paper">
 <div class="chart">${d.bins.map(([n, p, q]) => `<i title="${n} games · ${pct(p)} forecast · ${pct(q)} wins" style="height:${100 * q}%" data-x="${Math.round(100 * p)}%" data-y="${Math.round(100 * q)}%"></i>`).join("")}</div>
 <details><summary>Forecast &amp; win rate</summary>${table(
   ["Games", "Home forecast", "Home win rate"],
   d.bins.map(([n, p, q]) => [n, pct(p), pct(q)]),
 )}</details></div>
 <h2>2025–26 · Holdout</h2><div class="paper">${metrics({ "Court Lab": d.years[2026], Points: d.test["points/0.8/8/0.035/2.0"], Elo: d.test["Elo/48/0.85"], Trees: d.test.Trees, "Home only": d.test.Venue, "Neutral subset": d.neutral, "November subset": d.opening })}
 <details><summary>Method &amp; limitations</summary>
 <p>Net is opponent-adjusted offense minus defense per 100 possessions. Pace is possessions per 40 minutes. We count games with two conference IDs.</p>
 <p>We average both teams’ shot attempts minus offensive rebounds plus turnovers and 0.475 × free throw attempts. Missing boxes use 69 trips. Teams carry over 80% of their previous ratings relative to 104. We update after each game day.</p>
 <p>Win probability uses the net gap and home court. Neutral games have no home bonus. Injuries, transfers and betting lines are excluded. Locked probabilities are saved before game day. Points use a separate regression and can favor a different side in close games. Scores and snapshots for the initial archive are reconstructions. Replays use revised historical data.</p>
 <p>Lower log loss and Brier scores indicate better probability estimates. The log loss gap against Elo was −0.0273. Against the points model it was −0.00011, with a 95% game-day bootstrap interval of −0.00094 to +0.00068 across 5,000 draws.</p>
 <a href="https://kenpom.com/blog/stats-explained/">Possession methodology ↗</a></details></div>
 <h2>New model · Replay</h2><div class="paper">
 ${metrics({ "2025–26 · Current": experiment[2026].current, "2025–26 · Candidate": experiment[2026].candidate, "2026–27 · Current": experiment[2027].current, "2026–27 · Candidate": experiment[2027].candidate })}
 <details><summary>Through Dec 23, 2026 · Research only</summary>
 <p>265 win forecasts compared on 2019–25. The selected blend adds shot profiles, travel and opponent adjustments. Current-season results are historical reconstructions.</p>
 ${table(
   ["2026–27 · MAE", "Current", "Candidate"],
   ["Margin", "Total", "Team points"].map((s, i) => [
     s,
     experiment[2027].old_error[i].toFixed(2),
     experiment[2027].new_error[i].toFixed(2),
   ]),
 )}
 <a href="https://github.com/heimweh17/court-lab/blob/main/analysis/CHALLENGE.md">Study ↗</a></details></div>
 <h2>Rotation &amp; preseason polls</h2><div class="paper">
 ${metrics({ "2019–25 · Blend": [37562, 0.529059, 0.178705, 0.724908], "2019–25 · + Rotation shift": [37562, 0.528432, 0.178439, 0.72608], "2019–25 · + Polls": [37562, 0.528306, 0.178414, 0.726319], "2026 · Combined": [5752, 0.519489, 0.175992, 0.727051] })}
 <details><summary>162 configurations · Research only</summary><p>Recent playing time, preseason votes and scoring pace. The 2026 season is a repeat check. The 2027 season is excluded from selection.</p><a href="https://github.com/heimweh17/court-lab/blob/main/analysis/REFINEMENT.md">Study ↗</a></details></div>
 <h2>Rotation study · ${rotation.trials} trials</h2><div class="paper">
 ${metrics({ "2019–25 · Current": rotation.validation.Production, "2019–25 · Candidate": rotation.validation[rotation.winner], "2026 · Current": rotation.diagnostic.Production, "2026 · Candidate": rotation.diagnostic[rotation.winner] })}
 <details><summary>Candidate · research only</summary><p>${esc(rotation.winner)}. The candidate uses prior playing time, box scores and rest. Selected on 2019–25. The 2026 season is a repeat check. 2027 is excluded.</p><a href="https://github.com/heimweh17/court-lab/blob/main/analysis/rotation.md">Study ↗</a></details></div>
 <h2>Projected points</h2><div class="paper">${table(
   ["Mean error¹", "2019–25", "2026"],
   Object.entries(points.mae).map(([k, r]) => [
     k === "Court" ? "Ratings + court" : "+ Pace",
     ...r.map((n) => n.toFixed(2)),
   ]),
 )}
 <p>¹ Absolute points per team, including overtime. Each season uses earlier seasons only.</p></div>
 <h2>Annual validation</h2><div class="paper">${metrics(Object.fromEntries(Object.entries(d.years).slice(0, -1)))}</div>
 <h2>124 candidates</h2>
 <div class="controls"><select id="family" aria-label="Model family"><option value="">All models</option><option value="eff/">Efficiency</option><option value="points/">Points</option><option value="robust/">Capped efficiency</option><option value="Elo/">Elo</option><option value="other">Other models</option></select><select id="measure" aria-label="Metric"><option value="1">Log loss</option><option value="2">Brier</option><option value="3">Accuracy</option></select></div>
 <div class="paper"><details><summary>Selection &amp; parameters</summary><p>Models competed on pooled log loss from 2019 to 2025. Each season used prior seasons only, starting in 2014. Years refer to spring. Rating labels list carryover, prior games, minimum update rate and home points. Elo labels show update size and carryover.</p></details><div id="study"></div></div>`;
  function show() {
    const f = $("#family").value,
      k = +$("#measure").value;
    const rows = Object.entries(selection.validation).filter(([n]) =>
      f === "other" ? !n.includes("/") : n.startsWith(f),
    );
    rows.sort((a, b) => (a[1][k] - b[1][k]) * (k === 3 ? -1 : 1));
    $("#study").innerHTML = metrics(Object.fromEntries(rows));
  }
  $("#family").onchange = $("#measure").onchange = show;
  show();
}
const pages = {
  rank,
  trends,
  map: (id) => trends(id, true),
  teams,
  team: report,
  scores,
  game: center,
  compare,
  model,
};
async function route() {
  if (main.className === "rank" && $("#sort")) {
    boardState[Y] = {
      q: $("input").value,
      sort: $("#sort").value,
      pos: $("#board .scroll")?.scrollTop || 0,
    };
  }
  const token = ++rev;
  let [page, y, id] = location.hash.slice(1).split("/");
  if (!Object.hasOwn(pages, page)) page = "rank";
  const short = !["2026", "2027"].includes(y);
  if (short) {
    id = id || y;
    y = season.value;
    if (page === "scores" && /^202[56]-/.test(id))
      y = +id.slice(5, 7) > 6 ? String(+id.slice(0, 4) + 1) : id.slice(0, 4);
  }
  if (!["2026", "2027"].includes(y)) y = season.value;
  try {
    const data = (cache[y] ??= await (await fetch(y + ".json")).json());
    if (token !== rev) return;
    if (
      page === "game" &&
      short &&
      !data.games.some((g) => g[1] == id) &&
      /^\d+$/.test(id)
    ) {
      const other = y === "2026" ? "2027" : "2026";
      const prev = (cache[other] ??= await (
        await fetch(other + ".json")
      ).json());
      if (token !== rev) return;
      if (prev.games.some((g) => g[1] == id)) {
        location.replace("#game/" + other + "/" + id);
        return;
      }
    }
    if (page === "team" && !Object.hasOwn(data.teams, id)) {
      location.replace("#teams/" + y + "/");
      return;
    }
    if (short && id)
      history.replaceState(null, "", "#" + page + "/" + y + "/" + id);
    if (page === "compare") {
      cache.points ??= await (await fetch("points.json")).json();
      if (token !== rev) return;
    }
    if (["game", "team", "trends"].includes(page)) {
      const path = "details-" + y + ".json";
      const detail = (cache[path] ??= await (await fetch(path)).json());
      if (token !== rev) return;
      extra = detail;
    }
    const feed =
      y === "2027" && ["rank", "team", "scores", "game"].includes(page)
        ? await Promise.resolve(fetch("live.json", { cache: "no-store" }))
            .then((r) => r.json())
            .catch(() => ({}))
        : {};
    if (token !== rev) return;
    season.value = Y = y;
    D = data;
    T = D.teams;
    G = overlay(D.games, feed || {});
    R = Object.keys(T).sort((a, b) => T[b][8] - T[a][8]);
    const active =
      { map: "trends", team: "teams", game: "scores" }[page] || page;
    document.querySelectorAll("nav a").forEach((a) => {
      const key = a.hash.slice(1).split("/")[0];
      a.href = link(key);
      a.classList.toggle("active", key === active);
      if (key === active) a.setAttribute("aria-current", "page");
      else a.removeAttribute("aria-current");
    });
    $(".brand").href = link("rank");
    $("footer a").href = link("model");
    main.className =
      { team: "school", scores: "schedule", game: "match", compare: "predict" }[
        page
      ] || page;
    window.scrollTo(0, 0);
    if (page === "model") main.innerHTML = "<p>Loading…</p>";
    await pages[page](id);
    if (rev !== token) return;
    document.title =
      (page === "game"
        ? $(".rival b").textContent +
          " vs " +
          document.querySelectorAll(".rival b")[1].textContent
        : $("main h1")?.textContent || "Rankings") + " · Court Lab";
  } catch (error) {
    if (token !== rev) return;
    console.error(error);
    main.className = "";
    main.innerHTML = '<p>Page unavailable. <a href="#rank">Rankings →</a></p>';
  }
}
season.onchange = () => {
  let [page, , id] = location.hash.slice(1).split("/");
  if (page === "game") page = "scores";
  location.hash =
    "#" +
    (page || "rank") +
    "/" +
    season.value +
    "/" +
    (["team", "trends", "map", "compare"].includes(page) ? id || "" : "");
};
$(".skip").onclick = (e) => {
  e.preventDefault();
  main.focus();
};
window.onhashchange = route;
// Recheck an open scoreboard without interrupting a team search or moving the viewport.
setInterval(async () => {
  if (
    document.hidden ||
    Y !== "2027" ||
    window.offlineLogos ||
    !["match", "schedule"].includes(main.className)
  )
    return;
  const token = rev;
  try {
    const feed = await (await fetch("live.json", { cache: "no-store" })).json();
    if (rev !== token) return;
    G = overlay(D.games, feed);
    if (main.className === "schedule") $("main input")?.oninput();
    else if (!main.contains(document.activeElement))
      center(location.hash.split("/")[2]);
  } catch {
    /* Keep the most recent successful snapshot. */
  }
}, 120000);

route();
