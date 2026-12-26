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
const state = (g) =>
  g[5] != null
    ? "Final"
    : g[8]
      ? "Locked"
      : g[7] == null
        ? "Scheduled"
        : "Projection";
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
   [a, z, q],
   [h, x, p],
 ]
   .map(
     ([t, s, ch]) =>
       `<div class="side">${team(t)}${final ? '<span class="chance">' + pct(ch) + "</span>" : ""}<strong class="${final && s < Math.max(x, z) ? "lost" : ""}">${s ?? pct(ch)}</strong></div>`,
   )
   .join("")}
 ${!final && p != null ? `<div class="meter"><i style="width:${100 * q}%"></i></div>` : ""}</article>`;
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
  main.innerHTML = `<div class="hero" ${paint(id)}><em aria-hidden="true">${String(r).padStart(2, "0")}</em>${crest(id, false)}<h1><small>#${r}</small>${named(id)}</h1><span>${w}–${l}</span></div>
 ${stats([
   ["Net", sign(s)],
   ["Offense", num(o)],
   ["Defense", num(d)],
   ["Pace", num(pace)],
 ])}
 <div class="actions">Through ${day(D.through)}<a class="action" href="${link("compare", id)}">Predict ${arrow}</a></div>
 ${up.length ? "<h2>Upcoming</h2>" + cards(up) : ""}${done.length ? "<h2>Results</h2>" + cards(done) : ""}`;
}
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
function center(id) {
  const g = G.find((g) => g[1] == id);
  const [d, , h, a, v, x, z, p, stamp, ok] = g;
  const pa = pct(p == null ? null : 1 - p),
    ph = pct(p);
  main.innerHTML = `<h1>${state(g)}</h1>
 <div class="actions"><a href="${link("scores", d)}">← ${day(d)}</a><span>${v ? named(h) + " · Home" : "Neutral court"}</span></div>
 ${duel(a, h, z ?? pa, x ?? ph)}
 ${
   x != null
     ? stats([
         [named(a), pa],
         [named(h), ph],
         ["Forecast", stamp ? "Locked" : p == null ? "—" : "Replay"],
         [
           "Margin",
           (x > z ? esc(T[h][1]) : esc(T[a][1])) + " +" + Math.abs(x - z),
         ],
       ])
     : ""
 }
 <div class="actions"><span>${stamp ? "Locked · " + new Date(stamp).toUTCString() : x != null ? "" : p == null ? "No forecast saved" : "Ratings · " + day(D.through)}</span><a class="action" href="${link("compare", a + "_" + h + "_" + v)}">Predict ${arrow}</a></div>
 ${x != null && !ok ? "<p>Incomplete box score · 69 estimated possessions</p>" : ""}`;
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
    $("#result").innerHTML =
      a === b
        ? "<p>Choose different teams</p>"
        : duel(a, b, pct(1 - p), pct(p)) +
          `<div class="paper">${table(
            ["Team", "Net", "Off", "Def", "Pace"],
            [a, b].map((t) => [
              team(t),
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
  const [d, selection] = await Promise.all(
    ["audit.json", "selection.json"].map(async (path) =>
      (await fetch(path)).json(),
    ),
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
 <p>Win probability uses the net gap and home court. Neutral games have no home bonus. Injuries, transfers and betting lines are excluded. Locked forecasts are saved before game day. Replays use revised historical data.</p>
 <p>Lower log loss and Brier scores indicate better probability estimates. The log loss gap against Elo was −0.0273. Against the points model it was −0.00011, with a 95% game-day bootstrap interval of −0.00094 to +0.00068 across 5,000 draws.</p>
 <a href="https://kenpom.com/blog/stats-explained/">Possession methodology ↗</a></details></div>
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
    season.value = Y = y;
    D = data;
    T = D.teams;
    G = D.games;
    R = Object.keys(T).sort((a, b) => T[b][8] - T[a][8]);
    const active = { team: "teams", game: "scores" }[page] || page;
    document.querySelectorAll("nav a").forEach((a) => {
      const key = a.hash.slice(1).split("/")[0];
      a.href = link(key);
      a.classList.toggle("active", key === active);
      if (key === active) a.setAttribute("aria-current", "page");
      else a.removeAttribute("aria-current");
    });
    $(".brand").href = link("rank");
    season.disabled = page === "model";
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
    (["team", "compare"].includes(page) ? id || "" : "");
};
$(".skip").onclick = (e) => {
  e.preventDefault();
  main.focus();
};
window.onhashchange = route;
route();
