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
const day = (d) =>
  new Date(d + "T12:00:00").toLocaleDateString("en-US", {
    month: "short",
    day: "numeric",
    year: "numeric",
  });
const num = (x) => x.toFixed(1),
  sign = (x) => (x > 0 ? "+" : "") + num(x);
const cache = {};
let D,
  T,
  G,
  R,
  Y,
  rev = 0;
const link = (page, id) => "#" + page + "/" + Y + "/" + id;
function team(t) {
  let [name, abbr, color] = T[t];
  return `<a class="team" href="${link("team", t)}"><i style="--c:#${/^[0-9a-f]{6}$/i.test(color) ? color : "245395"}"></i>${esc(name)}</a>`;
}
function game(g) {
  const [d, id, h, a, v, x, z, p, stamp] = g;
  return `<article><small>${day(d)} · ${x != null ? "Final" : stamp ? "Locked" : "Projection"}${v ? "" : " · Neutral"}</small>
 ${[
   [a, z, p == null ? null : 1 - p],
   [h, x, p],
 ]
   .map(
     ([t, s, q]) =>
       `<div class="row">${team(t)}<span>${pct(q)}</span><b>${s ?? ""}</b></div>`,
   )
   .join("")}
 <a class="detail" aria-label="Game details for ${esc(T[a][0])} and ${esc(T[h][0])}" href="${link("game", id)}">›</a></article>`;
}
function table(head, rows) {
  return (
    '<div class="scroll"><table><thead><tr>' +
    head.map((s) => "<th>" + s + "</th>").join("") +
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
function rank() {
  let future = G.filter((g) => g[5] == null),
    list = future.length ? future : G.slice(-12);
  let date = future.length ? list[0][0] : list.at(-1)[0];
  list = list
    .filter((g) => g[0] == date)
    .sort((a, b) => T[b[2]][8] + T[b[3]][8] - T[a[2]][8] - T[a[3]][8]);
  main.innerHTML = `<section class="mast"><small>Men’s college basketball &nbsp; / &nbsp; Division I</small><h1>Power rankings</h1><div>${R.length} teams &nbsp; · &nbsp; Results through ${day(D.through)}</div></section>
 <div class="split"><section><div class="tools"><input type="search" aria-label="Find a team" placeholder="Find a team"><select aria-label="Sort by" id="sort"><option value="8">Net efficiency</option><option value="3">Offense</option><option value="4">Defense</option><option value="7">Tempo</option></select></div><div id="board"></div></section>
 <aside><h2>${future.length ? "Up next" : "Last finals"}</h2>${list.slice(0, 4).map(game).join("")}<a class="more" href="${link("scores", date)}">Full schedule →</a></aside></div>`;
  function render() {
    let k = +$("#sort").value;
    let rows = R.filter((t) =>
      T[t]
        .slice(0, 2)
        .join(" ")
        .toLowerCase()
        .includes($("input").value.trim().toLowerCase()),
    ).sort((a, b) => (T[b][k] - T[a][k]) * (k == 4 ? -1 : 1));
    $("#board").innerHTML = rows.length
      ? table(
          ["#", "Team", "W–L", "Net", "Off", "Def", "Pace"],
          rows.map((t) => {
            let [, , , o, d, w, l, pace, s] = T[t];
            return [
              R.indexOf(t) + 1,
              team(t),
              w + "–" + l,
              `<strong>${sign(s)}</strong>`,
              num(o),
              num(d),
              num(pace),
            ];
          }),
        )
      : "<p>No matching teams.</p>";
  }
  $("input").oninput = $("#sort").onchange = render;
  render();
}
function scores(id) {
  let dates = [...new Set(G.map((g) => g[0]))],
    key = dates.includes(id)
      ? id
      : G.find((g) => g[5] == null)?.[0] || dates.at(-1);
  let i = dates.indexOf(key);
  main.innerHTML = `<h1>Schedule & scores</h1><div class="tools"><button ${i ? "" : "disabled"}>Previous</button><select aria-label="Game date">${dates.map((d) => `<option value="${d}" ${key === d ? "selected" : ""}>${day(d)}</option>`).join("")}</select><button ${i + 1 == dates.length ? "disabled" : ""}>Next</button></div><p>Away team first · Percentages show win chances. Historical estimates are replays unless locked.</p><div class="cards">${G.filter(
    (g) => g[0] == key,
  )
    .map(game)
    .join("")}</div>`;
  const go = (d) => (location.hash = link("scores", d));
  $("main select").onchange = (e) => go(e.target.value);
  main
    .querySelectorAll("button")
    .forEach((b, j) => (b.onclick = () => go(dates[i + 2 * j - 1])));
}
function report(id) {
  let [name, , , o, d, w, l, pace, s] = T[id];
  let games = G.filter((g) => g[2] == id || g[3] == id);
  main.innerHTML =
    `<small>Ranked #${R.indexOf(id) + 1} · ${w}–${l}</small><h1>${esc(name)}</h1>${table(["Net", "Offense", "Defense", "Pace"], [[sign(s), num(o), num(d), num(pace)]])}<p>Through ${day(D.through)} · <a href="${link("compare", id)}">Predict a matchup →</a></p>` +
    [
      ["Upcoming", games.filter((g) => g[5] == null)],
      ["Results", games.filter((g) => g[5] != null).reverse()],
    ]
      .map(([title, gs]) =>
        gs.length
          ? "<h2>" +
            title +
            '</h2><div class="cards">' +
            gs.map(game).join("") +
            "</div>"
          : "",
      )
      .join("");
}
function duel(a, h, q) {
  return `<section class="duel"><div class="row">${team(a)}${team(h)}</div><div class="row"><b>${pct(q == null ? null : 1 - q)}</b><b>${pct(q)}</b></div>${q == null ? "" : `<div class="bar"><div style="width:${100 * (1 - q)}%"></div></div>`}</section>`;
}
function center(id) {
  let [d, , h, a, v, x, z, p, stamp, ok] = G.find((g) => g[1] == id);
  main.innerHTML = `<a href="${link("scores", d)}">${day(d)}</a> · ${v ? "Home court for " + esc(T[h][0]) : "Neutral court"}<h1>${x == null ? "Win forecast" : "Final · " + z + " – " + x}</h1>${duel(a, h, p)}<p>${stamp ? "Pregame forecast locked " + new Date(stamp).toUTCString() : x != null ? "Historical replay using earlier game days only." : p == null ? "No pregame forecast saved." : "Projection using current ratings. May change before tipoff."}</p>${x != null && !ok ? "<p>Incomplete box score. Possessions estimated at 69.</p>" : ""}<a href="#model">How probabilities work →</a>`;
}
function compare(id) {
  let a = T[id] ? id : R[0],
    b = R.find((t) => t != a);
  function options(t) {
    return [...R]
      .sort((a, b) => T[a][0].localeCompare(T[b][0]))
      .map(
        (k) =>
          `<option value="${k}" ${k == t ? "selected" : ""}>${esc(T[k][0])}</option>`,
      )
      .join("");
  }
  main.innerHTML = `<h1>Matchup lab</h1><div class="tools"><select aria-label="First team">${options(a)}</select><select aria-label="Second team">${options(b)}</select><select aria-label="Venue"><option value="0">Neutral</option><option value="-1">First at home</option><option value="1">Second at home</option></select></div><div id="result"></div><p>Hypothetical matchup using ratings through ${day(D.through)} and current model coefficients.</p>`;
  function draw() {
    let [a, b, v] = [...main.querySelectorAll("select")].map((s) => s.value);
    let [home, k] = D.weights;
    $("#result").innerHTML =
      a == b
        ? "<p>Choose different teams.</p>"
        : duel(a, b, 1 / (1 + Math.exp(-home * v - k * (T[b][8] - T[a][8])))) +
          table(
            ["Team", "Net", "Off", "Def", "Pace"],
            [a, b].map((t) => [
              team(t),
              sign(T[t][8]),
              ...[3, 4, 7].map((j) => num(T[t][j])),
            ]),
          );
  }
  main.querySelectorAll("select").forEach((s) => (s.onchange = draw));
  draw();
}
async function model() {
  const d = await (await fetch("audit.json")).json();
  const selection = await (await fetch("selection.json")).json();
  if (!location.hash.startsWith("#model")) return;
  let metrics = (obj) =>
    table(
      ["Model / year", "Games", "Log loss", "Brier", "Accuracy"],
      Object.entries(obj).map(([n, [count, ll, br, acc]]) => [
        n,
        count,
        ll.toFixed(4),
        br.toFixed(4),
        pct(acc),
      ]),
    );
  main.innerHTML = `<h1>Inside the model</h1><p>Net is offense minus defense per 100 possessions. Higher offense and lower defense are better. Pace estimates trips per 40 minutes. Only games with two conference IDs count.</p>
 <p>We average both teams’ shot attempts, minus offensive rebounds, plus turnovers and 0.475 × free throw attempts. Missing boxes use 69 trips. Each game day closes before new opponent-adjusted efficiencies enter the ratings. Teams retain 80% of last season’s ratings relative to 104.</p>
 <p>Win odds depend on the net rating gap and home court. Neutral games have no home bonus. The model does not see injuries, transfers or betting lines. <a href="https://kenpom.com/blog/stats-explained/">Possession methodology</a></p>
 <h2>2025–26 · Held-out season</h2>${metrics({ "Court Lab": d.years[2026], Points: d.test["points/0.8/8/0.035/2.0"], Elo: d.test["Elo/48/0.85"], Trees: d.test.Trees, "Home only": d.test.Venue, "Neutral subset": d.neutral, "November subset": d.opening })}
 <p>Lower log loss and Brier scores mean better probability estimates. Accuracy counts winner picks. Replays use revised source data, with no guarantee that all corrections were available at tipoff.</p>
 <p>Against Elo, the mean log loss difference was −0.0273. Against the points model it was only −0.00011. A 5,000-draw bootstrap over game days gave a 95% interval of −0.00094 to +0.00068 for the latter, so the advantage is uncertain.</p>
 <h2>Calibration</h2>${table(
   ["Games", "Mean listed home chance", "Observed wins"],
   d.bins.map(([n, p, q]) => [n, pct(p), pct(q)]),
 )}
 <h2>Annual validation</h2><p>124 candidates competed on pooled log loss from 2019 to 2025. Each season’s coefficients used previous seasons only, starting in 2014. Years refer to the spring tournament.</p>${metrics(Object.fromEntries(Object.entries(d.years).slice(0, -1)))}
 <h2>Explore the 124 candidates</h2><p>Filter the validation results by family. Rating labels list carryover, prior games, minimum update rate and home points. Elo labels show update size and carryover.</p>
 <div class="tools"><select id="family" aria-label="Model family"><option value="">All models</option><option value="eff/">Efficiency</option><option value="points/">Points</option><option value="robust/">Capped efficiency</option><option value="Elo/">Elo</option><option value="other">Other models</option></select><select id="measure" aria-label="Metric"><option value="1">Log loss</option><option value="2">Brier</option><option value="3">Accuracy</option></select></div><div id="study"></div>`;
 function showModels(){
  const f=$("#family").value, k=+$("#measure").value
  const rows=Object.entries(selection.validation).filter(([n])=>f==="other"?!n.includes("/"):n.startsWith(f))
  rows.sort((a,b)=>(a[1][k]-b[1][k])*(k===3?-1:1))
  $("#study").innerHTML=metrics(Object.fromEntries(rows))
 }
 $("#family").onchange=$("#measure").onchange=showModels
 showModels();
}
async function route() {
  const token = ++rev;
  let [page, y, id] = location.hash.slice(1).split("/");
  if (!["2026", "2027"].includes(y)) y = season.value;
  try {
    let data = (cache[y] ??= await (await fetch(y + ".json")).json());
    if (token !== rev) return;
    season.value = Y = y;
    D = data;
    T = D.teams;
    G = D.games;
    R = Object.keys(T).sort((a, b) => T[b][8] - T[a][8]);
    document
      .querySelectorAll("nav a")
      .forEach((a) =>
        a.classList.toggle("active", a.hash == "#" + (page || "rank")),
      );
    window.scrollTo(0, 0);
    await (
      { team: report, game: center, compare, scores, model, rank }[page] || rank
    )(id);
  } catch {
    main.innerHTML =
      '<p>Season or game unavailable. <a href="#rank">Back to rankings</a></p>';
  }
}
season.onchange = () => (location.hash = "#rank/" + season.value);
window.onhashchange = route;
route();
