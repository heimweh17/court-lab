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
  rev = 0,
  extra,
  teamsSort = "alpha",
  rankShowAll = false;
const openLists = new Set();

const named = (t) => esc(T[t][0]);
const abbr = (t) => esc(T[t][1]);
const alphabetical = () =>
  [...R].sort((a, b) => T[a][0].localeCompare(T[b][0]));
const search = (t, q) =>
  T[t].slice(0, 2).join(" ").toLowerCase().includes(q.trim().toLowerCase());
const findBox = (ph = "Find a team") =>
  `<input type="search" placeholder="${ph}" aria-label="Find a team" autocomplete="off">`;

const icon = (d) =>
  `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${d}"/></svg>`;
const arrow = icon("M5 12h14m-6-6 6 6-6 6");

const crest = (t, lazy = true) =>
  `<img alt="" decoding="async" ${lazy ? 'loading="lazy"' : ""} src="${window.offlineLogos?.[t] || "logos/" + t + ".png"}">`;
const crestBadge = (t, lazy = true) =>
  `<span class="crest-badge">${crest(t, lazy)}</span>`;

document.addEventListener(
  "error",
  (e) => {
    if (e.target.matches?.("main img")) {
      e.target.onerror = null;
      e.target.replaceWith(
        Object.assign(document.createElement("span"), {
          className: "fallback",
          textContent: "•",
        }),
      );
    }
  },
  true,
);

const team = (t, cls = "") =>
  `<a class="team${cls ? " " + cls : ""}" href="${link("team", t)}">${crest(t)}${named(t)}</a>`;
const label = (t) =>
  `<a class="team" href="${link("team", t)}">${crest(t)}${abbr(t)}</a>`;

const palette = {
  356: ["e04f0a", "12284b"],
  248: ["c8102e", "ffffff"],
  150: ["003d99", "ffffff"],
  238: ["1c1814", "e2bd7b"],
  26: ["1865a3", "f5c93b"],
  130: ["00274c", "ffcb05"],
  12: ["ab0520", "0c234b"],
  57: ["002b88", "fa4616"],
};

function hexLum(hex) {
  return hex.match(/../g).reduce((sum, h, i) => {
    const x = parseInt(h, 16) / 255;
    return (
      sum +
      [0.2126, 0.7152, 0.0722][i] *
        (x <= 0.04045 ? x / 12.92 : ((x + 0.055) / 1.055) ** 2.4)
    );
  }, 0);
}

function schoolHex(t) {
  return (
    palette[t]?.[0] ||
    (typeof T[t][2] === "string" && /^[0-9a-f]{6}$/i.test(T[t][2])
      ? T[t][2]
      : "173026")
  );
}

function barHex(t) {
  const primary = schoolHex(t);
  const lum = hexLum(primary);
  if (lum >= 0.035 && lum <= 0.72) return primary;
  const trim = palette[t]?.[1];
  if (trim && hexLum(trim) >= 0.035 && hexLum(trim) <= 0.72) return trim;
  return lum < 0.035 ? "5a6e66" : "4d5e57";
}

function paint(t) {
  const [c, trim] = palette[t] || [schoolHex(t)];
  const lum = hexLum(c);
  const ink = lum > 0.36 ? "0f1c16" : t == 238 ? "f2d492" : "ffffff";
  return `data-id="${t}" style="--c:#${c};--s:#${trim || (lum > 0.36 ? "0f1c16" : "ffffff")};--banner-ink:#${ink}"`;
}

function table(head, rows, cls = "") {
  return (
    `<div class="scroll"><table${cls ? ` class="${cls}"` : ""}><thead><tr>` +
    head
      .map((s) =>
        typeof s === "object"
          ? `<th scope="col" class="${s.cls || ""}"${s.attr || ""}>${s.label}</th>`
          : `<th scope="col">${s}</th>`,
      )
      .join("") +
    "</tr></thead><tbody>" +
    rows
      .map((row) => {
        const isObj = row && !Array.isArray(row);
        const cells = isObj ? row.cells : row;
        return (
          `<tr${isObj && row.cls ? ` class="${row.cls}"` : ""}>` +
          cells
            .map((c) =>
              c && typeof c === "object"
                ? `<td${c.cls ? ` class="${c.cls}"` : ""}>${c.html}</td>`
                : `<td>${c}</td>`,
            )
            .join("") +
          "</tr>"
        );
      })
      .join("") +
    "</tbody></table></div>"
  );
}

function kpis(rows, standalone = false) {
  return `<div class="kpi-strip${standalone ? " standalone" : ""}">${rows
    .map(([k, v]) => `<div class="kpi-tile"><small>${k}</small><b>${v}</b></div>`)
    .join("")}</div>`;
}

function panel(title, html, { sub = "", note = "", flush = false, cls = "" } = {}) {
  return `<section class="panel${cls ? " " + cls : ""}"><div class="panel-head"><h2>${title}</h2>${sub ? `<span class="panel-head-sub">${sub}</span>` : ""}</div><div class="panel-body${flush ? " flush" : ""}">${html}${note ? `<p class="fine">${note}</p>` : ""}</div></section>`;
}

function isStale(r) {
  if (!r || r.final) return false;
  const ts = Date.parse(r.at);
  return !Number.isFinite(ts) || Date.now() - ts >= 30 * 60 * 1000;
}

function etToday() {
  return new Date().toLocaleDateString("en-CA", { timeZone: "America/New_York" });
}

function defaultSlateDate(games) {
  const dates = [...new Set(games.map((g) => g[0]))].sort();
  if (!dates.length) return D.through;
  const today = etToday();
  if (dates.at(-1) < today) return dates.at(-1);
  if (dates.includes(today)) return today;
  const liveGame = games.find((g) => gameKind(g) === "live");
  if (liveGame) return liveGame[0];
  return dates.find((d) => d > today) || dates.at(-1);
}

function slateStatus(list, date) {
  const today = etToday();
  const hasLive = list.some((g) => gameKind(g) === "live");
  const hasStale = list.some((g) => gameKind(g) === "stale");
  const hasFinal = list.some((g) => gameKind(g) === "final");
  const hasUp = list.some((g) => g[5] == null && !g[10]);
  if (hasLive) return { label: "Live", live: true };
  if (hasFinal && hasUp) return { label: date === today ? "Today’s slate" : "Slate", live: false };
  if (hasStale && !hasUp) return { label: "Last score", live: false };
  if (hasFinal && !hasUp && !hasStale) return { label: "Finals", live: false };
  if (hasUp) return { label: date === today ? "Today’s slate" : "Up next", live: false };
  return { label: "Schedule", live: false };
}

function scoreLabel(g) {
  const r = g[10];
  if (!r) return "";
  if (r.final) return "Final";
  const phase = r.period <= 2 ? r.period + "H" : "OT" + (r.period - 2);
  return (isStale(r) ? "Last score" : "Live") + " · " + phase + " " + esc(r.clock);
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

function gameKind(g) {
  const r = g[10];
  if (r && !r.final) return isStale(r) ? "stale" : "live";
  if (g[5] != null) return "final";
  if (g[8]) return "locked";
  if (g[7] != null) return "projection";
  return "scheduled";
}

function statePill(g, dark = false) {
  const kind = gameKind(g);
  const txt =
    scoreLabel(g) ||
    (kind === "final"
      ? "Final"
      : kind === "locked"
        ? "Locked"
        : kind === "projection"
          ? "Projection"
          : "Scheduled");
  if (dark) {
    const map = {
      live: "pill-dark-live",
      stale: "pill-dark-gold",
      locked: "pill-dark-gold",
      final: "pill-dark-neutral",
      projection: "pill-dark-neutral",
      scheduled: "pill-dark-neutral",
    };
    return `<span class="pill ${map[kind]}">${txt}</span>`;
  }
  const map = {
    live: "pill-live",
    stale: "pill-stale",
    locked: "pill-locked",
    final: "pill-final",
    projection: "pill-proj",
    scheduled: "pill-final",
  };
  return `<span class="pill ${map[kind]}">${txt}</span>`;
}

function game(g, withDate = true) {
  const [d, id, h, a, v, x, z, p, stamp] = g;
  const final = x != null,
    kind = gameKind(g),
    started = final || kind === "live" || kind === "stale",
    q = p == null ? null : 1 - p;
  const tags = [
    withDate ? `<span>${day(d, false)}</span>` : "",
    statePill(g),
    !v ? `<span>Neutral</span>` : "",
    final && p != null
      ? `<span class="tag-note">${stamp ? "Locked" : "Replay"}</span>`
      : (kind === "live" || kind === "stale") && p != null
        ? `<span class="tag-note">Pre-game</span>`
        : "",
  ]
    .filter(Boolean)
    .join("");
  const sAway = g[10]?.score[1] ?? z;
  const sHome = g[10]?.score[0] ?? x;
  const maxScore = Math.max(sAway ?? 0, sHome ?? 0);
  const bar =
    !started && p != null
      ? `<div class="meter" style="--away-c:#${barHex(a)};--home-c:#${barHex(h)}"><i style="width:${(100 * q).toFixed(1)}%"></i></div>`
      : "";
  return `<article class="game" data-kind="${kind}">
    <a class="detail" href="${link("game", id)}" aria-label="${named(a)} ${v ? "at" : "vs"} ${named(h)}, ${day(d)}">
      <span class="detail-left">${tags}</span>${arrow}
    </a>
    ${[
      [a, sAway, q],
      [h, sHome, p],
    ]
      .map(([t, s, ch]) => {
        const lost = final && s < maxScore;
        const showChance = started && p != null;
        return `<div class="side">${team(t, lost ? "loser" : "")}${showChance ? `<span class="chance">${pct(ch)}</span>` : ""}<strong class="${lost ? "lost" : ""}${showChance ? "" : " no-chance"}">${s ?? pct(ch)}</strong></div>`;
      })
      .join("")}
    ${bar}
  </article>`;
}

const cards = (list, dates = true) =>
  '<div class="cards">' + list.map((g) => game(g, dates)).join("") + "</div>";

/* ---------- RANKINGS (#rank) ---------- */

function computeWeeklyDeltas() {
  const weeks = extra?.weeks || [];
  if (weeks.length < 2) return null;
  const prev = weeks[weeks.length - 2][1];
  const curr = weeks[weeks.length - 1][1];
  const prevMap = {};
  prev.forEach((id, i) => (prevMap[id] = i + 1));
  const deltas = {};
  curr.forEach((id, i) => {
    if (prevMap[id] != null) deltas[id] = prevMap[id] - (i + 1);
  });
  return { prevDate: weeks[weeks.length - 2][0], currDate: weeks[weeks.length - 1][0], deltas };
}

function buildMiniMap() {
  const W = 420, H = 312, L = 40, R_PAD = 14, T_PAD = 18, B = H - 34;
  const PW = W - L - R_PAD, PH = B - T_PAD;
  const vals = (j) => R.map((t) => T[t][j]);
  const [xmin, xmax] = [Math.floor(Math.min(...vals(3))) - 1, Math.ceil(Math.max(...vals(3))) + 1];
  const [ymin, ymax] = [Math.floor(Math.min(...vals(4))) - 1, Math.ceil(Math.max(...vals(4))) + 1];
  const px = (t) => L + (PW * (T[t][3] - xmin)) / (xmax - xmin);
  const py = (t) => T_PAD + (PH * (T[t][4] - ymin)) / (ymax - ymin);
  const mean = (j) => R.reduce((s, k) => s + T[k][j], 0) / R.length;
  const cx = L + (PW * (mean(3) - xmin)) / (xmax - xmin);
  const cy = T_PAD + (PH * (mean(4) - ymin)) / (ymax - ymin);

  let grid = "";
  for (let i = 0; i <= 4; i++) {
    const gx = L + (PW * i) / 4;
    const gy = T_PAD + (PH * i) / 4;
    grid += `<line x1="${gx}" y1="${T_PAD}" x2="${gx}" y2="${B}" stroke="#e7dfd0"/>`;
    grid += `<line x1="${L}" y1="${gy}" x2="${L + PW}" y2="${gy}" stroke="#e7dfd0"/>`;
    grid += `<text class="mm-tick" x="${gx + (i === 0 ? 5 : 0)}" y="${B + 15}" text-anchor="middle">${Math.round(xmin + (i * (xmax - xmin)) / 4)}</text>`;
    grid += `<text class="mm-tick" x="${L - 6}" y="${gy + (i === 4 ? 0 : 3)}" text-anchor="end">${Math.round(ymin + (i * (ymax - ymin)) / 4)}</text>`;
  }

  const restDots = R.slice(25)
    .map((t) => `<circle class="mm-dot" data-tid="${t}" cx="${px(t).toFixed(1)}" cy="${py(t).toFixed(1)}" r="2.7" fill="rgba(23,48,38,0.24)"/>`)
    .join("");
  const topDots = R.slice(0, 25)
    .reverse()
    .map((t) => `<circle class="mm-dot" data-tid="${t}" cx="${px(t).toFixed(1)}" cy="${py(t).toFixed(1)}" r="4.6" fill="#${barHex(t)}" stroke="#fbf8f1" stroke-width="1.2"/>`)
    .join("");
  const placed = [];
  const offsets = [
    [7, -6, "start"],
    [-7, -6, "end"],
    [7, 11, "start"],
    [-7, 11, "end"],
    [0, -10, "middle"],
    [0, 15, "middle"],
    [12, 3, "start"],
    [-12, 3, "end"],
  ];
  const topLabels = R.slice(0, 5)
    .map((t) => {
      const cx = px(t), cy = py(t);
      const txt = abbr(t);
      const estW = Math.max(24, txt.length * 6.4);
      let chosen = [cx + 7, cy - 6, "start"];
      for (const [dx, dy, anchor] of offsets) {
        const lx = cx + dx, ly = cy + dy;
        const x1 = anchor === "start" ? lx : anchor === "end" ? lx - estW : lx - estW / 2;
        const x2 = x1 + estW;
        const y1 = ly - 9, y2 = ly + 2;
        if (x1 < L + 2 || x2 > L + PW - 2 || y1 < T_PAD + 2 || y2 > B - 2) continue;
        const hit = placed.some((b) => !(x2 < b[0] - 2 || x1 > b[1] + 2 || y2 < b[2] - 2 || y1 > b[3] + 2));
        if (!hit) {
          chosen = [lx, ly, anchor];
          placed.push([x1, x2, y1, y2]);
          break;
        }
      }
      return `<text class="mm-lbl" x="${chosen[0].toFixed(1)}" y="${chosen[1].toFixed(1)}" text-anchor="${chosen[2]}">${txt}</text>`;
    })
    .join("");

  const html = `<section class="panel">
    <div class="panel-head">
      <h2>Offense × Defense</h2>
      <a class="panel-head-link" href="${link("map", R[0])}">Full map →</a>
    </div>
    <div class="panel-body flush">
      <div class="mini-map-wrap">
        <svg class="mini-map-svg" viewBox="0 0 ${W} ${H}" role="img" aria-label="Offense versus defense efficiency map">
          ${grid}
          <text class="mm-axis" x="${L}" y="11" text-anchor="start">↑ Better defense</text>
          <text class="mm-axis" x="${L + PW}" y="${H - 3}" text-anchor="end">Better offense →</text>
          <text class="mm-quad" x="${L + PW - 6}" y="${T_PAD + 12}" text-anchor="end">Elite</text>
          <text class="mm-quad" x="${L + 6}" y="${T_PAD + 12}" text-anchor="start">Defense</text>
          <text class="mm-quad" x="${L + PW - 6}" y="${B - 6}" text-anchor="end">Offense</text>
          <text class="mm-quad" x="${L + 6}" y="${B - 6}" text-anchor="start">Below avg</text>
          <line x1="${cx}" y1="${T_PAD}" x2="${cx}" y2="${B}" stroke="#c29b47" stroke-dasharray="3 3"/>
          <line x1="${L}" y1="${cy}" x2="${L + PW}" y2="${cy}" stroke="#c29b47" stroke-dasharray="3 3"/>
          ${restDots}
          ${topDots}
          ${topLabels}
          <circle id="mmFocus" cx="${px(R[0]).toFixed(1)}" cy="${py(R[0]).toFixed(1)}" r="8" fill="none" stroke="#e86526" stroke-width="2" pointer-events="none"/>
        </svg>
      </div>
      <div class="mini-map-readout" id="mmReadout"></div>
    </div>
  </section>`;

  return { html, px, py };
}

function buildMoversCard(weekly, failed = false) {
  if (failed) {
    return `<section class="panel" id="moversCard">
      <div class="panel-head">
        <h2>This week’s movers</h2>
      </div>
      <div class="panel-body">
        <div class="inline-fallback">
          <span>Weekly movers unavailable</span>
          <button type="button" class="retry-btn" id="retryDetails">Retry</button>
        </div>
      </div>
    </section>`;
  }
  if (!weekly) {
    return `<section class="panel" id="moversCard">
      <div class="panel-head">
        <h2>This week’s movers</h2>
      </div>
      <div class="panel-body"><p class="empty-msg" style="padding:18px 8px">Loading…</p></div>
    </section>`;
  }
  const entries = Object.entries(weekly.deltas).filter(([t, d]) => d !== 0 && T[t]);
  if (!entries.length) return "";
  const risers = entries.filter(([, d]) => d > 0).sort((a, b) => b[1] - a[1]).slice(0, 4);
  const fallers = entries.filter(([, d]) => d < 0).sort((a, b) => a[1] - b[1]).slice(0, 4);

  const renderItem = ([t, d], cls) => `<a class="mover-item" href="${link("team", t)}" title="${named(t)}">
    ${crest(t)}
    <div class="mover-info"><b><span class="mv-full">${named(t)}</span><span class="mv-abbr">${abbr(t)}</span></b><small>#${R.indexOf(t) + 1} · ${T[t][5]}–${T[t][6]}</small></div>
    <span class="mover-badge ${cls}">${d > 0 ? "+" : "−"}${Math.abs(d)}</span>
  </a>`;

  return `<section class="panel" id="moversCard">
    <div class="panel-head">
      <h2>This week’s movers</h2>
      <a class="panel-head-link" href="${link("trends")}">Trends →</a>
    </div>
    <div class="panel-body flush">
      <div class="movers-cols">
        <div class="movers-col">
          <div class="movers-label up">▲ Biggest risers</div>
          ${risers.map((e) => renderItem(e, "up")).join("")}
        </div>
        <div class="movers-col">
          <div class="movers-label down">▼ Biggest drops</div>
          ${fallers.map((e) => renderItem(e, "down")).join("")}
        </div>
      </div>
    </div>
  </section>`;
}

function rank() {
  const date = defaultSlateDate(G);
  const slatePriority = (g) => {
    const k = gameKind(g);
    return k === "live" ? 0 : k === "stale" ? 1 : k === "locked" ? 2 : 3;
  };
  const slateAll = G.filter((g) => g[0] === date).sort(
    (a, b) =>
      slatePriority(a) - slatePriority(b) ||
      T[b[2]][8] + T[b[3]][8] - (T[a[2]][8] + T[a[3]][8]),
  );
  const slate = slateAll.slice(0, 6);
  const { label: slateTitle, live: slateIsLive } = slateStatus(slateAll, date);

  const maxNet = Math.max(1, T[R[0]][8]);
  let weekly = extra ? computeWeeklyDeltas() : null;
  const miniMap = buildMiniMap();
  const moversHtml = buildMoversCard(weekly, false);

  const banners = R.slice(0, 5)
    .map((t, i) => {
      const [, , , o, d, w, l, , net] = T[t];
      return `<a class="hanger${i === 0 ? " hanger-champ" : ""}" href="${link("team", t)}" aria-label="Rank ${i + 1}, ${named(t)}">
        <div class="flag" ${paint(t)}>
          <span class="flag-rank">${i === 0 ? "NO. 1" : "#" + (i + 1)}</span>
          ${crestBadge(t, false)}
          <div class="flag-info">
            <b class="${T[t][0].length > 10 ? "long" : ""}">${named(t)}</b>
            <div class="flag-stats"><span>${w}–${l}</span><span class="sep">·</span><span>${sign(net)}</span></div>
          </div>
          ${i === 0 ? `<div class="flag-sub">OFF ${num(o)} · DEF ${num(d)}</div>` : ""}
        </div>
      </a>`;
    })
    .join("");

  const ticker = slate
    .map((g) => {
      const [, id, h, a, , x, z, p] = g;
      const final = x != null;
      const kind = gameKind(g);
      const sAway = g[10]?.score[1] ?? z;
      const sHome = g[10]?.score[0] ?? x;
      const maxS = Math.max(sAway ?? 0, sHome ?? 0);
      const lbl =
        scoreLabel(g) ||
        (kind === "final"
          ? "Final"
          : kind === "locked"
            ? "Locked"
            : kind === "projection"
              ? "Pre-game"
              : "Scheduled");
      return `<a class="tick-card" href="${link("game", id)}">
        <div class="tick-hd${kind === "live" ? " is-live" : kind === "stale" ? " is-stale" : ""}"><span>${lbl}</span><span>${day(g[0], false)}</span></div>
        <div class="tick-row${final && sAway < maxS ? " lost" : ""}"><span>${abbr(a)}</span><strong>${sAway ?? pct(p == null ? null : 1 - p)}</strong></div>
        <div class="tick-row${final && sHome < maxS ? " lost" : ""}"><span>${abbr(h)}</span><strong>${sHome ?? pct(p)}</strong></div>
      </a>`;
    })
    .join("");

  main.innerHTML = `
    <div class="rafters" aria-label="Top 5 championship banners">
      <div class="flags">${banners}</div>
    </div>

    <div class="slate-strip" aria-label="Featured games">
      <div class="slate-strip-head">
        <span class="${slateIsLive ? "is-live" : ""}">${slateTitle} · ${day(date, false)}</span>
        <a href="${link("scores", date)}">All ${slateAll.length} ${slateAll.length === 1 ? "game" : "games"} ${arrow}</a>
      </div>
      <div class="slate-ticker">${ticker || '<div class="empty-msg on-dark" style="grid-column:1/-1;padding:12px">No games scheduled</div>'}</div>
    </div>

    <div class="rankings-layout">
      <section class="panel board">
        <div class="tools">
          <div class="board-title">
            <h1>Rankings</h1>
            <span class="asof"><span id="count"></span> · Through ${day(D.through)}</span>
          </div>
          ${findBox("Find a team")}
          <select id="sort" aria-label="Sort by">
            <option value="8">Net efficiency</option>
            <option value="3">Offense</option>
            <option value="4">Defense</option>
            <option value="7">Pace</option>
          </select>
        </div>
        <div id="board"></div>
        <button type="button" id="toggleAll" class="show-all-btn"></button>
      </section>

      <aside class="rankings-rail" aria-label="Efficiency map and weekly movers">
        ${miniMap.html}
        ${moversHtml}
      </aside>
    </div>`;

  // Wire mini-map hover/click
  const readout = $("#mmReadout");
  const focusRing = $("#mmFocus");
  const showDot = (t) => {
    focusRing.setAttribute("cx", miniMap.px(t).toFixed(1));
    focusRing.setAttribute("cy", miniMap.py(t).toFixed(1));
    readout.innerHTML = `<span><strong>#${R.indexOf(t) + 1} ${named(t)}</strong> · OFF ${num(T[t][3])} · DEF ${num(T[t][4])}</span><a href="${link("team", t)}">Report →</a>`;
  };
  showDot(R[0]);
  main.querySelectorAll(".mm-dot").forEach((dot) => {
    const tid = dot.dataset.tid;
    dot.addEventListener("pointerenter", () => showDot(tid));
    dot.addEventListener("click", () => {
      location.hash = link("team", tid);
    });
  });

  function render() {
    const k = +$("#sort").value;
    const q = $(".board input").value.trim();
    const isFiltered = Boolean(q) || k !== 8;
    const allRows = R.filter((t) => search(t, q)).sort(
      (a, b) => (T[b][k] - T[a][k]) * (k == 4 ? -1 : 1),
    );
    const rows = isFiltered || rankShowAll ? allRows : allRows.slice(0, 25);

    $("#count").textContent = isFiltered
      ? `${allRows.length} ${allRows.length === 1 ? "team" : "teams"}`
      : rankShowAll
        ? `All ${allRows.length} teams`
        : `Top 25 of ${allRows.length}`;

    const toggleBtn = $("#toggleAll");
    if (isFiltered || allRows.length <= 25) {
      toggleBtn.hidden = true;
    } else {
      toggleBtn.hidden = false;
      toggleBtn.textContent = rankShowAll
        ? "Show top 25 only"
        : `Show all ${allRows.length} Division I teams`;
    }

    const colHead = (labelTxt, idx) => ({
      label: labelTxt,
      cls: "sortable" + (k === idx ? " sorted" + (idx === 4 ? " asc" : "") : ""),
      attr: ` data-sort="${idx}"`,
    });
    $("#board").innerHTML = rows.length
      ? table(
          [
            "#",
            "Team",
            "W–L",
            colHead("Net", 8),
            colHead("Off", 3),
            colHead("Def", 4),
            colHead("Pace", 7),
          ],
          rows.map((t) => {
            const [, , , o, d, w, l, pace, s] = T[t];
            const r = R.indexOf(t) + 1;
            const sparkW = Math.min(100, Math.round((Math.abs(s) / maxNet) * 100));
            const delta = weekly?.deltas[t] ?? 0;
            const deltaHtml = weekly
              ? `<span class="rank-delta ${delta > 0 ? "up" : delta < 0 ? "down" : ""}">${delta ? (delta > 0 ? "▲" : "▼") + Math.abs(delta) : "—"}</span>`
              : "";
            return {
              cells: [
                `<span class="rank-cell"><span class="rk-box${r <= 5 ? " top5" : r <= 25 ? " top25" : ""}">${r}</span>${deltaHtml}</span>`,
                team(t),
                w + "–" + l,
                {
                  html: `<span class="net-cell">${sign(s)}<span class="net-spark${s < 0 ? " neg" : ""}"><i style="width:${sparkW}%"></i></span></span>`,
                  cls: k === 8 ? "sorted-col" : "",
                },
                { html: num(o), cls: k === 3 ? "sorted-col" : "" },
                { html: num(d), cls: k === 4 ? "sorted-col" : "" },
                { html: num(pace), cls: k === 7 ? "sorted-col" : "" },
              ],
            };
          }),
        )
      : '<p class="empty-msg">No matching teams</p>';

    $("#board").querySelectorAll("th[data-sort]").forEach((th) => {
      th.onclick = () => {
        $("#sort").value = th.dataset.sort;
        render();
      };
    });
    main.dataset.sort = k;
  }

  $("#toggleAll").onclick = () => {
    rankShowAll = !rankShowAll;
    render();
  };

  const saved = boardState[Y];
  if (saved) {
    $(".board input").value = saved.q;
    $("#sort").value = saved.sort;
  }
  $(".board input").oninput = $("#sort").onchange = render;
  render();
  if (saved?.scrollY) window.scrollTo(0, saved.scrollY);

  // Non-blocking independent load of weekly details for movers & table deltas
  const token = rev;
  const hydrateDetails = async (y) => {
    const path = "details-" + y + ".json";
    try {
      const detail = await seasonDetails(path);
      if (token !== rev || Y !== y) return;
      cache[path] = extra = detail;
      weekly = computeWeeklyDeltas();
      const mc = $("#moversCard");
      if (mc) mc.outerHTML = buildMoversCard(weekly, false);
      render();
    } catch {
      if (token !== rev || Y !== y) return;
      const mc = $("#moversCard");
      if (mc) {
        mc.outerHTML = buildMoversCard(null, true);
        $("#retryDetails")?.addEventListener("click", () => {
          const btn = $("#retryDetails");
          if (btn) btn.textContent = "Loading…";
          hydrateDetails(y);
        });
      }
    }
  };
  if (extra && cache["details-" + Y + ".json"]) {
    weekly = computeWeeklyDeltas();
    const mc = $("#moversCard");
    if (mc) mc.outerHTML = buildMoversCard(weekly, false);
    render();
  } else {
    hydrateDetails(Y);
  }
}

/* ---------- TEAMS DIRECTORY (#teams) ---------- */

function teams() {
  main.innerHTML = `
    <div class="page-head">
      <h1>Teams</h1>
      <span class="page-meta" id="dirCount">${R.length} teams</span>
    </div>
    <div class="controls on-dark">
      ${findBox("Find a team")}
      <div class="segmented" role="group" aria-label="Sort teams">
        <button type="button" data-dirsort="alpha" class="${teamsSort === "alpha" ? "active" : ""}">A–Z</button>
        <button type="button" data-dirsort="rank" class="${teamsSort === "rank" ? "active" : ""}">Rank</button>
      </div>
    </div>
    <div class="directory"></div>`;

  function draw() {
    const q = $("main input").value;
    const base = teamsSort === "rank" ? R : alphabetical();
    const list = base.filter((t) => search(t, q));
    $("#dirCount").textContent =
      list.length + (list.length === 1 ? " team" : " teams");
    $(".directory").innerHTML = list.length
      ? list
          .map((t) => {
            const [, , , , , w, l, , net] = T[t];
            return `<a class="dir-card" ${paint(t)} href="${link("team", t)}">
              ${crest(t)}
              <div class="dir-name"><b>${named(t)}</b><span>${w}–${l} · ${sign(net)}</span></div>
              <span class="dir-rank">#${R.indexOf(t) + 1}</span>
            </a>`;
          })
          .join("")
      : '<p class="empty-msg on-dark" style="grid-column:1/-1">No matching teams</p>';
  }

  $("main input").oninput = draw;
  main.querySelectorAll("[data-dirsort]").forEach((btn) => {
    btn.onclick = () => {
      teamsSort = btn.dataset.dirsort;
      main.querySelectorAll("[data-dirsort]").forEach((b) =>
        b.classList.toggle("active", b === btn),
      );
      draw();
    };
  });
  draw();
}

/* ---------- SCHEDULE (#scores) ---------- */

function scores(id) {
  const dates = [...new Set(G.map((g) => g[0]))].sort(),
    key = dates.includes(id) ? id : defaultSlateDate(G);
  const i = dates.indexOf(key);

  main.innerHTML = `
    <div class="page-head">
      <h1>Schedule</h1>
      <span class="page-meta" id="slateCount"></span>
    </div>
    <div class="controls on-dark">
      <button type="button" class="icon-btn" id="prevDay" aria-label="Previous game day" ${i ? "" : "disabled"}>${icon("M15 5l-7 7 7 7")}</button>
      <select aria-label="Game date">${dates.map((d) => `<option value="${d}" ${key === d ? "selected" : ""}>${day(d)}</option>`).join("")}</select>
      <button type="button" class="icon-btn" id="nextDay" aria-label="Next game day" ${i + 1 === dates.length ? "" : "disabled"}>${icon("M9 5l7 7-7 7")}</button>
      ${findBox("Search all dates")}
    </div>
    <div id="results"></div>`;

  const go = (d) => (location.hash = link("scores", d));
  $("main select").onchange = (e) => go(e.target.value);
  $("#prevDay").onclick = () => dates[i - 1] && go(dates[i - 1]);
  $("#nextDay").onclick = () => dates[i + 1] && go(dates[i + 1]);

  function draw() {
    const q = $("main input").value.trim();
    $("main select").disabled = !!q;
    $("#prevDay").disabled = !!q || !dates[i - 1];
    $("#nextDay").disabled = !!q || !dates[i + 1];
    const list = G.filter((g) =>
      q ? search(g[2], q) || search(g[3], q) : g[0] === key,
    );
    $("#slateCount").textContent = q
      ? `${list.length} matching · All dates`
      : `${list.length} ${list.length === 1 ? "game" : "games"} · ${day(key)}`;
    $("#results").innerHTML = list.length
      ? cards(list, !!q)
      : '<p class="empty-msg on-dark">No games</p>';
  }
  $("main input").oninput = draw;
  draw();
}

/* ---------- TEAM DOSSIER (#team) ---------- */

function record(list, t) {
  const wins = list.filter((g) => (g[2] == t) === g[5] > g[6]).length;
  return wins + "–" + (list.length - wins);
}

function teamSparkline(id) {
  const weeks = extra?.weeks || [];
  if (weeks.length < 2) return "";
  const ptsData = weeks.map(([d, order]) => ({ d, r: order.indexOf(+id) + 1 }));
  const ranks = ptsData.map((x) => x.r);
  const minR = Math.max(1, Math.min(...ranks) - 1);
  const maxR = Math.max(...ranks) + 2;
  const W = 960, H = 108, padX = 14, padY = 14;
  const px = (i) => padX + ((W - padX * 2) * i) / (ptsData.length - 1);
  const py = (r) => padY + ((H - padY * 2) * (r - minR)) / Math.max(1, maxR - minR);
  const poly = ptsData.map((x, i) => `${px(i).toFixed(1)},${py(x.r).toFixed(1)}`).join(" ");
  const dots = ptsData.map((x, i) => `<circle cx="${px(i).toFixed(1)}" cy="${py(x.r).toFixed(1)}" r="4.5" fill="#e86526" stroke="#fbf8f1" stroke-width="2"/>`).join("");
  const best = Math.min(...ranks);
  return panel(
    "Rank trajectory",
    `<div class="team-spark-wrap">
      <svg class="team-spark-svg" viewBox="0 0 ${W} ${H}" role="img" aria-label="Weekly rank trajectory">
        <line x1="${padX}" y1="${padY}" x2="${W - padX}" y2="${padY}" stroke="#ddd3bf" stroke-dasharray="3 3"/>
        <line x1="${padX}" y1="${H - padY}" x2="${W - padX}" y2="${H - padY}" stroke="#ddd3bf" stroke-dasharray="3 3"/>
        <polyline fill="none" stroke="#e86526" stroke-width="2.6" stroke-linejoin="round" stroke-linecap="round" points="${poly}"/>
        ${dots}
      </svg>
      <div class="team-spark-meta">
        <span>Peak #${best} · ${day(ptsData[0].d, false)}–${day(ptsData.at(-1).d, false)}</span>
        <a href="${link("trends", id)}">Full chart →</a>
      </div>
    </div>`,
    { sub: `${weeks.length} weeks`, flush: true },
  );
}

function report(id) {
  const [, , , o, d, w, l, pace, s] = T[id],
    r = R.indexOf(id) + 1;
  const gs = G.filter((g) => g[2] == id || g[3] == id),
    inProg = gs.filter((g) => g[5] == null && g[10] && !g[10].final),
    done = gs.filter((g) => g[5] != null).reverse(),
    up = gs.filter((g) => g[5] == null && !(g[10] && !g[10].final));
  const reportKey = Y + "/" + id;

  function activeStrip(list) {
    if (!list.length) return "";
    const rows = list
      .map((g) => {
        const [dt, gid, h, a, v] = g,
          home = h == id,
          opp = home ? a : h,
          kind = gameKind(g),
          pair = home ? g[10].score : g[10].score.slice().reverse(),
          lbl = scoreLabel(g);
        return `<a class="fixture" href="${link("game", gid)}">
          <time datetime="${dt}">${day(dt, false)}</time>
          <span class="site-tag">${!v ? "N" : home ? "vs" : "@"}</span>
          ${crest(opp)}
          <div class="fixture-opp"><b>${named(opp)}</b><span class="fixture-sub${kind === "live" ? " is-live" : ""}">${lbl}</span></div>
          <strong><span class="${kind === "live" ? "live-dot" : "stale-dot"}"></span><span class="fixture-score">${pair.join("–")}</span></strong>
          ${arrow}
        </a>`;
      })
      .join("");
    const anyLive = list.some((g) => gameKind(g) === "live");
    return `<div class="match-section">${panel(anyLive ? "In progress" : "Last score", rows, { sub: anyLive ? "Live scoreboard" : "Snapshot", flush: true })}</div>`;
  }

  function fixtures(list, final) {
    if (!list.length) return "";
    const title = final ? "Results" : "Upcoming";
    const key = reportKey + "/" + title;
    const rows = list.map((g) => {
      const [dt, gid, h, a, v, x, z, p] = g,
        home = h == id,
        opp = home ? a : h;
      const [us, them] = home ? [x, z] : [z, x];
      let value;
      if (final) {
        const won = us > them;
        value = `<span class="stamp ${won ? "win" : "loss"}">${won ? "W" : "L"}</span><span class="fixture-score">${us}–${them}</span>`;
      } else {
        value = p == null ? "—" : pct(home ? p : 1 - p);
      }
      const subNote =
        final && g[10]
          ? `<span class="fixture-sub" title="Score from live scoreboard; pending daily ratings update">Pending rating</span>`
          : "";
      return `<a class="fixture" href="${link("game", gid)}">
        <time datetime="${dt}">${day(dt, false)}</time>
        <span class="site-tag">${!v ? "N" : home ? "vs" : "@"}</span>
        ${crest(opp)}
        <div class="fixture-opp"><b>${named(opp)}</b>${subNote}</div>
        <strong>${value}</strong>
        ${arrow}
      </a>`;
    });
    const body = `<div class="fixtures-list">${rows.slice(0, 4).join("")}</div>${
      list.length > 4
        ? `<details data-list="${key}" ${openLists.has(key) ? "open" : ""}><summary><span>${final ? "All results" : "All upcoming"} (${list.length})</span><span>Show less</span></summary><div class="fixtures-list">${rows.slice(4).join("")}</div></details>`
        : ""
    }`;
    return panel(title, body, {
      sub: final ? "Score" : "Pre-game %",
      flush: true,
      cls: "fixtures",
    });
  }

  const spark = extra ? teamSparkline(id) : "";

  main.innerHTML = `
    <div class="locker-hero">
      <div class="locker-crest" ${paint(id)}>${crestBadge(id, false)}</div>
      <div class="locker-mid">
        <span class="locker-kicker">Varsity Dossier · Rank #${r}</span>
        <h1>${named(id)}</h1>
        <div class="locker-tools">
          <a href="${link("trends", id)}">${icon("M3 17l6-6 4 3 8-9M15 5h6v6")} Rank history</a>
          <a href="${link("map", id)}">${icon("M3 3v18h18M8 15h.1M12 8h.1M17 12h.1M20 4h.1")} Offense × defense</a>
          <a class="action" href="${link("compare", id)}">Predict ${arrow}</a>
        </div>
      </div>
      <div class="locker-rec">
        <b>${w}–${l}</b>
        <span>Through ${day(D.through)}</span>
      </div>
    </div>
    ${kpis([
      ["Net efficiency", sign(s)],
      ["Offense", num(o)],
      ["Defense", num(d)],
      ["Pace", num(pace)],
    ])}
    ${activeStrip(inProg)}
    <div class="pair">${fixtures(done, true)}${fixtures(up, false)}</div>
    ${profile(id, done.filter((g) => !g[10]), spark)}`;

  main.querySelectorAll("[data-list]").forEach(
    (el) =>
      (el.ontoggle = () => {
        if (el.open) openLists.add(el.dataset.list);
        else openLists.delete(el.dataset.list);
      }),
  );
}

function profile(id, done, spark = "") {
  if (!done.length) return spark ? `<div class="match-section">${spark}</div>` : "";
  const scores = done.map((g) => (g[2] == id ? [g[5], g[6]] : [g[6], g[5]]));
  const avg = (i) =>
    scores.length
      ? num(scores.reduce((n, r) => n + r[i], 0) / scores.length)
      : "—";
  const boxes = done
    .map((g) => extra?.games?.[g[1]]?.[7]?.[g[2] == id ? 0 : 1])
    .filter(Boolean);
  const sum = (i) => boxes.reduce((n, b) => n + b[i], 0);
  const rate = (i, j) => (sum(j) ? pct(sum(i) / sum(j)) : "—");
  const agg = (i) => {
    const values = boxes.map((b) => b[i]).filter((n) => n != null);
    return values.length
      ? num(values.reduce((a, b) => a + b, 0) / values.length)
      : "—";
  };
  const splits = [
    ["Home", done.filter((g) => g[4] && g[2] == id)],
    ["Away", done.filter((g) => g[4] && g[3] == id)],
    ["Neutral", done.filter((g) => !g[4])],
    ["Last 10", done.slice(0, 10)],
  ];

  const perGameHtml = `
    <div class="pergame-head">
      <div><small>Points</small><b>${avg(0)}</b></div>
      <div><small>Allowed</small><b>${avg(1)}</b></div>
    </div>
    <div class="pergame-grid">
      ${[
        ["FG", rate(0, 1)],
        ["Rebounds", agg(6)],
        ["3PT", rate(2, 3)],
        ["Assists", agg(8)],
        ["FT", rate(4, 5)],
        ["Turnovers", agg(9)],
        ["Steals", agg(10)],
        ["Blocks", agg(11)],
      ]
        .map(([k, v]) => `<div class="pergame-item"><span>${k}</span><b>${v}</b></div>`)
        .join("")}
    </div>`;

  return `${spark ? `<div class="match-section">${spark}</div>` : ""}<div class="pair">
    ${panel(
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
      { flush: true },
    )}
    ${extra ? panel("Per game", perGameHtml, { flush: true }) : panel("Per game", '<p class="empty-msg" style="padding:20px 12px">Box score averages unavailable</p>', { flush: true })}
  </div>`;
}

/* ---------- DUEL COMPONENT (#game & #compare) ---------- */

function duel(a, h, first, second, { aMeta = "", hMeta = "", winner = null, prob = null } = {}) {
  const bar =
    prob != null
      ? `<div class="duel-prob"><i style="width:${(100 * (1 - prob)).toFixed(1)}%;background:#${barHex(a)}"></i><i style="width:${(100 * prob).toFixed(1)}%;background:#${barHex(h)}"></i></div>`
      : "";
  return `<div class="duel">
    <span class="duel-vs" aria-hidden="true">VS</span>
    ${[
      [a, first, aMeta, "away"],
      [h, second, hMeta, "home"],
    ]
      .map(([t, val, meta, side]) => {
        const cls = winner ? (winner === side ? " is-winner" : " is-loser") : "";
        return `<a class="rival${cls}" ${paint(t)} href="${link("team", t)}">
          ${crestBadge(t, false)}
          ${meta ? `<span class="rival-meta">${meta}</span>` : ""}
          <b>${named(t)}</b>
          <strong>${val}</strong>
        </a>`;
      })
      .join("")}
  </div>${bar}`;
}

/* ---------- PREVIOUS MEETINGS ---------- */

function meetings(g) {
  const [d, , h, a] = g;
  const list = extra.history
    .concat(G.filter((r) => r[5] != null).map((r) => [Y, ...r.slice(0, 7)]))
    .filter(
      ([, dt, , u, w]) => dt < d && ((h == u && a == w) || (a == u && h == w)),
    )
    .reverse();

  if (!list.length) {
    return `<div class="match-section">${panel("Previous meetings", '<p class="empty-msg">No meetings since 2021–22</p>', { flush: true })}</div>`;
  }

  const rows = list
    .map(([y, dt, gid, t, b, v, x, z]) => {
      const local = +y >= 2026;
      const href = local
        ? "#game/" + y + "/" + gid
        : "https://www.espn.com/mens-college-basketball/game/_/gameId/" + gid;
      return `<a class="meeting" href="${href}">
        <div class="meeting-when">
          <time datetime="${dt}">${day(dt)}</time>
          <span>${v ? "at " + abbr(t) : "Neutral"}</span>
        </div>
        <div class="meeting-score">
          <span class="meeting-team${z > x ? " winner" : ""}">${crest(b)}${abbr(b)} ${z}</span>
          <span class="meeting-sep">–</span>
          <span class="meeting-team${x > z ? " winner" : ""}">${crest(t)}${abbr(t)} ${x}</span>
        </div>
        ${local ? arrow : icon("M5 19L19 5M6 5h13v13")}
      </a>`;
    })
    .join("");

  return `<div class="match-section">${panel("Previous meetings", rows, { sub: `${list.length} since 2021–22`, flush: true })}</div>`;
}

/* ---------- GAME CENTER (#game) ---------- */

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
  const sAway = g[10]?.score[1] ?? z;
  const sHome = g[10]?.score[0] ?? x;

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
    .map(([text, path]) => `<span>${icon(path)}${esc(text)}</span>`)
    .join("");

  const liveStamp = g[10]
    ? `<span>Score · ${new Date(g[10].at).toLocaleString("en-US", { timeZone: "America/New_York", month: "short", day: "numeric", hour: "numeric", minute: "2-digit" })} ET</span>`
    : "";

  const line = periods.length
    ? `<div class="match-section">${panel(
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
            [label(a), ...periods[1], z],
            [label(h), ...periods[0], x],
          ],
        ),
        { flush: true, cls: "linescore" },
      )}</div>`
    : "";

  const statDefs = [
    ["FG", 0, true, true],
    ["3PT", 1, true, true],
    ["FT", 2, true, true],
    ["Rebounds", 6, false, true],
    ["Offensive reb.", 7, false, true],
    ["Assists", 8, false, true],
    ["Turnovers", 9, false, false],
    ["Steals", 10, false, true],
    ["Blocks", 11, false, true],
    ["Fouls", 12, false, false],
    ["In the paint", 13, false, true],
    ["Fast break", 14, false, true],
    ["Largest lead", 15, false, true],
  ];

  const box = boxes.every(Boolean)
    ? (() => {
        const ac = "#" + barHex(a),
          hc = "#" + barHex(h);
        const rowsHtml = statDefs
          .map(([name, i, isShot, higherBetter]) => {
            if (!isShot && boxes.every((b) => b[i] == null)) return "";
            const ba = boxes[1],
              bh = boxes[0];
            let aTxt, hTxt, aNum, hNum;
            if (isShot) {
              const n = i * 2;
              aNum = ba[n + 1] ? ba[n] / ba[n + 1] : 0;
              hNum = bh[n + 1] ? bh[n] / bh[n + 1] : 0;
              aTxt = `${ba[n]}–${ba[n + 1]}${ba[n + 1] ? ` <small>${pct(aNum)}</small>` : ""}`;
              hTxt = `${bh[n]}–${bh[n + 1]}${bh[n + 1] ? ` <small>${pct(hNum)}</small>` : ""}`;
            } else {
              aNum = ba[i] ?? 0;
              hNum = bh[i] ?? 0;
              aTxt = ba[i] ?? "—";
              hTxt = bh[i] ?? "—";
            }
            const sum = aNum + hNum;
            const aPct = sum > 0 ? Math.max(8, Math.round((aNum / sum) * 100)) : 50;
            const hPct = sum > 0 ? Math.max(8, Math.round((hNum / sum) * 100)) : 50;
            const aLeads = aNum !== hNum && (higherBetter ? aNum > hNum : aNum < hNum);
            const hLeads = aNum !== hNum && (higherBetter ? hNum > aNum : hNum < aNum);
            return `<div class="comp-row">
              <div class="comp-val away${aLeads ? " lead" : hLeads ? " trail" : ""}">${aTxt}</div>
              <div class="comp-mid">
                <span>${name}</span>
                <div class="comp-bar">
                  <div class="away-bar"><i style="width:${aPct}%;background:${aLeads ? ac : "#a7b3ad"}"></i></div>
                  <div class="home-bar"><i style="width:${hPct}%;background:${hLeads ? hc : "#a7b3ad"}"></i></div>
                </div>
              </div>
              <div class="comp-val home${hLeads ? " lead" : aLeads ? " trail" : ""}">${hTxt}</div>
            </div>`;
          })
          .join("");
        return panel(
          "Team stats",
          `<div class="comp-head">${label(a)}${label(h)}</div><div class="comp-table">${rowsHtml}</div>`,
          { flush: true },
        );
      })()
    : "";

  const leaders = players.every((l) => l.length)
    ? `<div class="match-section">${panel(
        "Scoring leaders",
        `<div class="leaders-grid">${[1, 0]
          .map((i) =>
            table(
              [label(i ? a : h), "PTS", "REB", "AST"],
              players[i].map(([name, ...r]) => [esc(name), ...r]),
            ),
          )
          .join("")}</div>`,
        { flush: true },
      )}</div>`
    : "";

  // Use official season dataset D.games (never live-overlaid G) and match snapshot cutoff
  const snapCutoff = !final ? D.through : d;
  const recent = (t) =>
    D.games
      .filter(
        (r) =>
          r[0] < d &&
          r[0] <= snapCutoff &&
          r[5] != null &&
          (r[2] == t || r[3] == t),
      )
      .slice(-5);

  const snapRows = [
    ["Record", A[3] + "–" + A[4], H[3] + "–" + H[4]],
    [
      "Last 5",
      ...[a, h].map((t) => {
        const side = t === a ? A : H;
        // Only old season files omit the frozen field. Explicit null means unknown.
        if (side.length > 6) return side[6]?.join("–") ?? "—";
        const list = recent(t);
        return list.length ? record(list, t) : "—";
      }),
    ],
    ...["Rank", "Offense", "Defense", "Pace¹"].map((k, j) => [
      k,
      ...[A, H].map((s) => (j ? num(s[j === 3 ? 5 : j]) : "#" + s[0])),
    ]),
  ];

  const kind = gameKind(g);
  const started = final || kind === "live" || kind === "stale";
  const badge = stamp
    ? `<span class="pill pill-locked">Locked</span>`
    : final
      ? `<span class="pill pill-replay">Replay</span>`
      : `<span class="pill pill-proj">Pre-game</span>`;
  const fmtLock = (s) =>
    new Date(s).toLocaleString("en-US", {
      month: "short",
      day: "numeric",
      year: "numeric",
      hour: "numeric",
      minute: "2-digit",
      timeZone: "UTC",
    }) + " UTC";
  const note = stamp
    ? `${badge}<span>Pre-game odds · Locked ${fmtLock(stamp)}</span>`
    : final
      ? `${badge}<span>Historical replay</span>`
      : `${badge}<span>Pre-game odds · Through ${day(D.through)}</span>`;

  const forecast =
    p == null
      ? ""
      : panel(
          started && !final ? "Pre-game forecast" : "Forecast",
          table(
            ["", label(a), label(h)],
            [
              [started && !final ? "Win (pre-game)" : "Win", pct(1 - p), pct(p)],
              ["Points", ...projected.map(num)],
              ["Margin", sign(projected[0] - projected[1]), sign(projected[1] - projected[0])],
            ],
          ) +
            `<div class="projection"><div><span>Total points</span><b>${num(projected[0] + projected[1])}</b></div><div><span>Est. possessions</span><b>${num((A[5] + H[5]) / 2)}</b></div></div>`,
          { note },
        );

  const context = panel(
    final ? "Pregame snapshot" : "Snapshot",
    table(["", label(a), label(h)], snapRows),
    { note: (stamp ? `Locked ${fmtLock(stamp)} · ` : !final ? `Through ${day(D.through)} · ` : "") + "¹ Pace adjusted toward 69 possessions." },
  );

  const statusText =
    g[10] && !final
      ? scoreLabel(g)
      : final
        ? "Final" +
          (periods[0]?.length > 2
            ? " · " + (periods[0].length === 3 ? "OT" : periods[0].length - 2 + "OT")
            : "")
        : stamp
          ? "Locked"
          : "Matchup";
  const statusPill = `<span class="pill ${
    g[10] && !final
      ? isStale(g[10])
        ? "pill-dark-gold"
        : "pill-dark-live"
      : stamp
        ? "pill-dark-gold"
        : "pill-dark-neutral"
  }">${statusText}</span>`;

  const winner = final && sAway !== sHome ? (sAway > sHome ? "away" : "home") : null;
  const duelHtml = duel(
    a,
    h,
    sAway ?? pct(p == null ? null : 1 - p),
    sHome ?? pct(p),
    {
      aMeta: `#${A[0]} · ${A[3]}–${A[4]}`,
      hMeta: `#${H[0]} · ${H[3]}–${H[4]}`,
      winner,
      prob: !started && p != null ? p : null,
    },
  );

  const lower =
    final && box
      ? `${leaders}<div class="match-grid">${box}<div class="match-stack">${forecast}${context}</div></div>`
      : `${leaders}<div class="pair">${forecast}${context}</div>`;

  main.innerHTML = `
    <div class="scorebook">
      <div class="gameday">
        <a href="${link("scores", d)}">← ${day(d)}</a>
        <h1>${statusPill}</h1>
        <span class="venue-tag">${v ? abbr(h) + " · Home" : "Neutral court"}</span>
      </div>
      ${event ? `<div class="event-ribbon">${esc(event)}</div>` : ""}
      ${duelHtml}
      <div class="ticket">
        <div class="ticket-meta">${meta}${liveStamp}</div>
        <div class="ticket-actions">
          <a class="ext-link" href="https://www.espn.com/mens-college-basketball/game/_/gameId/${g[1]}">ESPN ↗</a>
          <a class="action" href="${link("compare", a + "_" + h + "_" + v)}">Simulate ${arrow}</a>
        </div>
      </div>
    </div>
    ${line}
    ${lower}
    ${meetings(g)}`;
}

/* ---------- TRENDS & OFFENSE × DEFENSE MAP ---------- */

function trends(id = "", mapMode = false) {
  let selected = [...new Set(id.split("_").filter((t) => R.includes(t)))].slice(0, 4);
  if (!selected.length) selected = R.slice(0, mapMode ? 1 : 3);
  if (mapMode) selected = selected.slice(0, 1);
  const colors = ["#e86526", "#135241", "#1e569c", "#a62236"];
  const weeks = extra?.weeks || [];
  let week = weeks.length - 1;

  main.innerHTML = `
    <div class="page-head">
      <h1>${mapMode ? "Offense × defense" : "Rank trends"}</h1>
      <div class="segmented" role="tablist" aria-label="Chart mode">
        <a href="${link("trends", selected.join("_"))}" id="tabTrends" class="${mapMode ? "" : "active"}">Rank trends</a>
        <a href="${link("map", selected.join("_"))}" id="tabMap" class="${mapMode ? "active" : ""}">Offense × defense</a>
      </div>
    </div>
    <div class="controls on-dark">
      <input id="lookup" type="search" autocomplete="off" aria-label="Find team" list="schools" placeholder="${mapMode ? "Find team" : "Add team to compare"}">
      <datalist id="schools">${alphabetical().map((t) => `<option value="${named(t)}"></option>`).join("")}</datalist>
      ${mapMode ? '<select id="limit" aria-label="Rank range"><option value="400">All teams</option><option value="100">Top 100</option><option value="25">Top 25</option></select>' : ""}
      <button type="button" id="reset">Reset</button>
    </div>
    <div class="panel">
      <div id="legend" class="legend"></div>
      <div id="plot"></div>
      <div id="cursor"></div>
    </div>
    <div id="numbers"></div>`;

  const lookup = $("#lookup");
  function choose(t) {
    if (!t) return;
    if (mapMode) {
      selected = [t];
      if (R.indexOf(t) >= +$("#limit").value) $("#limit").value = "400";
    } else if (!selected.includes(t)) {
      selected = [...selected.slice(0, 3), t];
    }
    lookup.value = "";
    draw();
  }
  const exact = () =>
    R.find((t) => T[t][0].toLowerCase() === lookup.value.trim().toLowerCase());
  lookup.onchange = () => choose(exact());
  lookup.oninput = (e) => {
    if (!e.inputType || e.inputType === "insertReplacementText") choose(exact());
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
    $("#tabTrends").href = link("trends", ids);
    $("#tabMap").href = link("map", ids);

    const plot = $("#plot"),
      w = Math.max(240, plot.clientWidth - 32),
      h = w < 500 ? 290 : 370,
      L = 52,
      B = h - 42,
      W = w - 70,
      H = B - 24;
    const text = (x, y, s, a = "middle", cls = "") =>
      `<text x="${x}" y="${y}" text-anchor="${a}"${cls ? ` class="${cls}"` : ""}>${s}</text>`;
    const line = (x, y, u, v, c = "#e2d8c5", dash = "") =>
      `<path stroke="${c}"${dash ? ` stroke-dasharray="${dash}"` : ""} d="M${x} ${y}L${u} ${v}"/>`;
    const dot = (x, y, r, c, stroke = "none", sw = 0) =>
      `<circle cx="${x}" cy="${y}" r="${r}" fill="${c}" stroke="${stroke}" stroke-width="${sw}"/>`;

    let svg = "";
    const rankOf = (i, t) => weeks[i][1].indexOf(+t) + 1;
    const xPos = (i) => L + (W * i) / Math.max(1, weeks.length - 1);
    const ticks = w < 500 ? 3 : 6;
    const selection = $("#legend");

    function legend() {
      selection.innerHTML = selected
        .map(
          (t, j) =>
            `<div class="legend-chip" style="--series:${mapMode ? "#" + barHex(t) : colors[j]}">
              <span class="legend-swatch${mapMode ? " map-swatch" : ""}"></span>
              ${team(t)}
              <b>#${mapMode ? R.indexOf(t) + 1 : rankOf(week, t)}</b>
              ${!mapMode && selected.length > 1 ? `<button type="button" aria-label="Remove ${named(t)}" data-drop="${t}">×</button>` : ""}
            </div>`,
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
        const vals = list.map((t) => T[t][j]);
        return [Math.floor(Math.min(...vals)) - 1, Math.ceil(Math.max(...vals)) + 1];
      };
      const [xmin, xmax] = bounds(3),
        [ymin, ymax] = bounds(4);
      const px = (t) => L + (W * (T[t][3] - xmin)) / (xmax - xmin),
        py = (t) => 24 + (H * (T[t][4] - ymin)) / (ymax - ymin);

      for (let i = 0; i <= ticks; i++) {
        const u = L + (W * i) / ticks,
          v = 24 + (H * i) / ticks;
        svg +=
          line(u, 24, u, B, "#e7dfd0") +
          line(L, v, L + W, v, "#e7dfd0") +
          text(u, B + 18, Math.round(xmin + (i * (xmax - xmin)) / ticks)) +
          text(L - 8, v + 4, Math.round(ymin + (i * (ymax - ymin)) / ticks), "end");
      }

      svg +=
        text(L, 14, "↑ Better defense", "start", "axis-label") +
        text(L + W, h - 4, "Better offense →", "end", "axis-label") +
        text(L + W - 8, 40, "Elite", "end", "quad-label") +
        text(L + 8, 40, "Defense", "start", "quad-label") +
        text(L + W - 8, B - 8, "Offense", "end", "quad-label") +
        text(L + 8, B - 8, "Below avg", "start", "quad-label");

      const t = selected[0];
      const mean = (j) => R.reduce((sum, k) => sum + T[k][j], 0) / R.length;
      const cx = L + (W * (mean(3) - xmin)) / (xmax - xmin),
        cy = 24 + (H * (mean(4) - ymin)) / (ymax - ymin);
      if (cx > L && cx < L + W) svg += line(cx, 24, cx, B, "#c29b47", "4 4");
      if (cy > 24 && cy < B) svg += line(L, cy, L + W, cy, "#c29b47", "4 4");

      svg +=
        list
          .map((k) => dot(px(k), py(k), list.length > 100 ? 3.2 : 5, "rgba(23, 48, 38, 0.36)"))
          .join("") +
        dot(px(t), py(t), 12, "rgba(232, 101, 38, 0.28)") +
        dot(px(t), py(t), 7.5, "#" + barHex(t), "#fbf8f1", 2) +
        '<circle id="hoverDot" visibility="hidden" r="8" stroke="#e86526" fill="none" stroke-width="2.2"/>';

      const nearest = (e) => {
        const rect = plot.querySelector("svg").getBoundingClientRect();
        const dist = (k) =>
          Math.hypot(px(k) - (e.clientX - rect.left), py(k) - (e.clientY - rect.top));
        return list.reduce((a, b) => (dist(a) < dist(b) ? a : b));
      };
      const read = (k) => {
        $("#cursor").innerHTML =
          `<span class="cursor-team">${named(k)}</span><span class="cursor-stats">#${R.indexOf(k) + 1} · OFF ${num(T[k][3])} · DEF ${num(T[k][4])} · NET ${sign(T[k][8])}</span>`;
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

      $("#numbers").innerHTML = `
        ${kpis([
          ["Offense", num(T[t][3])],
          ["Defense", num(T[t][4])],
          ["Net", sign(T[t][8])],
          ["Pace", num(T[t][7])],
        ])}
        <div class="panel" style="margin-top:16px">
          <div class="plot-footer" style="border-top:0">
            <span>Through ${day(D.through)}</span>
            <a class="action" href="${link("team", t)}">Team report ${arrow}</a>
          </div>
        </div>`;
    } else {
      const max = Math.max(
        6,
        ...weeks.flatMap((_, i) => selected.map((t) => rankOf(i, t))),
      );
      const step = Math.ceil((max - 1) / 5),
        yPos = (n) => 24 + (H * (n - 1)) / (5 * step);

      for (let j = 0; j <= 5; j++) {
        const n = j * step + 1;
        svg += line(L, yPos(n), L + W, yPos(n), "#e7dfd0") + text(L - 8, yPos(n) + 4, "#" + n, "end");
      }
      const take = Math.max(1, Math.ceil((weeks.length - 1) / ticks));
      weeks.forEach(([d], i) => {
        if ((weeks.length - 1 - i) % take === 0)
          svg += text(xPos(i), B + 20, day(d, false), i === weeks.length - 1 ? "end" : "middle");
      });

      svg += '<path id="marker" stroke="#c29b47" stroke-width="1.5" stroke-dasharray="4 3" d="M0 18V' + B + '"/>';
      selected.forEach((t, j) => {
        svg +=
          `<polyline fill="none" stroke="${colors[j]}" stroke-width="3" stroke-linejoin="round" stroke-linecap="round" points="${weeks.map((_, i) => xPos(i) + "," + yPos(rankOf(i, t))).join(" ")}"/>` +
          weeks.map((_, i) => dot(xPos(i), yPos(rankOf(i, t)), 4.5, colors[j], "#fbf8f1", 1.5)).join("");
      });

      $("#cursor").innerHTML =
        `<span></span><input type="range" min="0" max="${weeks.length - 1}" value="${week}" aria-label="Week">`;
      const setWeek = (i) => {
        week = i;
        $("#cursor input").value = i;
        $("#cursor span").textContent = day(weeks[i][0]);
        $("#marker").setAttribute("transform", `translate(${xPos(i)} 0)`);
        selection.querySelectorAll("b").forEach((b, j) => (b.textContent = "#" + rankOf(i, selected[j])));
      };
      $("#cursor input").oninput = (e) => setWeek(+e.target.value);
      plot.onclick = (e) => {
        const rect = plot.querySelector("svg").getBoundingClientRect();
        setWeek(
          Math.max(0, Math.min(weeks.length - 1, Math.round(((e.clientX - rect.left - L) / W) * (weeks.length - 1)))),
        );
      };

      $("#numbers").innerHTML = panel(
        "Weekly ranks",
        table(
          ["Through", ...selected.map(abbr)],
          weeks
            .map(([d], i) => [
              day(d, false),
              ...selected.map((t) => {
                const delta = i ? rankOf(i - 1, t) - rankOf(i, t) : 0;
                return (
                  "#" +
                  rankOf(i, t) +
                  (delta
                    ? `<span class="trend-delta ${delta > 0 ? "up" : "down"}">${delta > 0 ? "↑" : "↓"}${Math.abs(delta)}</span>`
                    : "")
                );
              }),
            ])
            .reverse(),
        ),
        { flush: true },
      );
      plot.sync = () => setWeek(week);
    }

    plot.innerHTML = `<svg role="img" aria-label="${mapMode ? "Adjusted offense and defense" : "Weekly rankings"}" width="100%" height="${h}">${svg}</svg>`;
    plot.sync?.();
  }

  draw();
  const watch = new ResizeObserver(() => {
    if (!main.contains(lookup) || !location.hash.startsWith(mapMode ? "#map" : "#trends"))
      watch.disconnect();
    else
      requestAnimationFrame(() => {
        if (main.contains(lookup)) draw();
      });
  });
  watch.observe($("#plot"));
}

/* ---------- PREDICT / SIMULATOR (#compare) ---------- */

function compare(id = "") {
  const [one, two, venue] = id.split("_"),
    a = Object.hasOwn(T, one) ? one : R[0],
    b = Object.hasOwn(T, two) ? two : R.find((t) => t != a);
  const list = alphabetical();
  const options = (t) =>
    list
      .map((k) => `<option value="${k}" ${k === t ? "selected" : ""}>${named(k)}</option>`)
      .join("");

  main.innerHTML = `
    <div class="page-head">
      <h1>Predict</h1>
      <span class="pill pill-sim">Simulation · ${day(D.through)}</span>
    </div>
    <div class="controls on-dark predict-bar">
      <select aria-label="First team">${options(a)}</select>
      <button type="button" class="icon-btn" id="swapTeams" aria-label="Swap teams">${icon("M3 8h18l-5-5M21 16H3l5 5")}</button>
      <select aria-label="Second team">${options(b)}</select>
      <select aria-label="Venue">
        <option value="0">Neutral court</option>
        <option value="-1">First at home</option>
        <option value="1">Second at home</option>
      </select>
    </div>
    <div id="result"></div>`;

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
      base +
      off * (T[t][3] - 104) +
      def * (T[u][4] - 104) +
      courtBonus * edge +
      speed * (tempo(t) + tempo(u));
    const pA = project(a, b, -v),
      pB = project(b, a, +v);

    $("#result").innerHTML =
      a === b
        ? '<p class="empty-msg on-dark">Choose two different teams</p>'
        : `<div class="predict-card">
            ${duel(a, b, pct(1 - p), pct(p), {
              aMeta: `#${R.indexOf(a) + 1} · ${T[a][5]}–${T[a][6]}`,
              hMeta: `#${R.indexOf(b) + 1} · ${T[b][5]}–${T[b][6]}`,
              prob: p,
            })}
            ${table(
              ["Team", "Proj. pts", "Net", "Off", "Def", "Pace"],
              [
                [a, pA],
                [b, pB],
              ].map(([t, pts]) => [
                team(t),
                { html: `<b>${num(pts)}</b>` },
                sign(T[t][8]),
                ...[3, 4, 7].map((j) => num(T[t][j])),
              ]),
            )}
            <div class="predict-summary">
              <span>Projected total <b>${num(pA + pB)}</b> · <b>${abbr(pA >= pB ? a : b)}</b> by <b>${num(Math.abs(pA - pB))}</b></span>
              <span>Current ratings · Through ${day(D.through)}</span>
            </div>
          </div>`;
  }

  $("#swapTeams").onclick = () => {
    [first.value, second.value] = [second.value, first.value];
    court.value = String(-Number(court.value));
    draw();
  };
  first.onchange = second.onchange = court.onchange = draw;
  draw();
}

/* ---------- MODEL & RESEARCH (#model) ---------- */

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

  const metrics = (obj, highlightKeys = []) =>
    '<div class="metrics">' +
    table(
      ["Model / year", "Games", "Log loss", "Brier", "Accuracy"],
      Object.entries(obj).map(([n, [count, ll, br, acc]]) => ({
        cls: highlightKeys.includes(n) ? "highlight" : "",
        cells: [
          esc(n),
          count.toLocaleString("en-US"),
          ll.toFixed(4),
          br.toFixed(4),
          pct(acc),
        ],
      })),
    ) +
    "</div>";

  const [total, ll, , acc] = d.years[2026];

  main.innerHTML = `
    <div class="page-head">
      <h1>Model</h1>
      <span class="page-meta">Evaluation &amp; methodology</span>
    </div>
    ${kpis(
      [
        ["Test season", "2025–26"],
        ["Games", total.toLocaleString("en-US")],
        ["Accuracy", pct(acc)],
        ["Log loss", ll.toFixed(4)],
      ],
      true,
    )}

    <div class="model-section">${panel(
      "Calibration",
      `<div class="calibration-wrap">
        <div class="chart-axis-y"><span>100%</span><span>75%</span><span>50%</span><span>25%</span><span>0%</span></div>
        <div class="chart">
          <svg class="cal-diag" viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">
            <line x1="0" y1="100" x2="100" y2="0" stroke="rgba(232,101,38,0.68)" stroke-width="1.6" stroke-dasharray="4 4" vector-effect="non-scaling-stroke"/>
          </svg>
          ${d.bins
            .map(
              ([n, p, q]) =>
                `<i title="${n} games · ${pct(p)} forecast · ${pct(q)} wins" style="height:${100 * q}%" data-x="${Math.round(100 * p)}%" data-y="${Math.round(100 * q)}%"></i>`,
            )
            .join("")}
        </div>
      </div>
      <details><summary>Forecast &amp; win rate table</summary>${table(
        ["Games", "Home forecast", "Home win rate"],
        d.bins.map(([n, p, q]) => [n, pct(p), pct(q)]),
      )}</details>`,
      { sub: "Forecast → Actual wins", flush: true },
    )}</div>

    <div class="model-section">${panel(
      "2025–26 · Holdout",
      metrics(
        {
          "Court Lab": d.years[2026],
          Points: d.test["points/0.8/8/0.035/2.0"],
          Elo: d.test["Elo/48/0.85"],
          Trees: d.test.Trees,
          "Home only": d.test.Venue,
          "Neutral subset": d.neutral,
          "November subset": d.opening,
        },
        ["Court Lab"],
      ) +
        `<details><summary>Method &amp; limitations</summary><div class="model-notes">
          <p>Net is opponent-adjusted offense minus defense per 100 possessions. Pace is possessions per 40 minutes. We count games with two conference IDs.</p>
          <p>We average both teams’ shot attempts minus offensive rebounds plus turnovers and 0.475 × free throw attempts. Missing boxes use 69 trips. Teams carry over 80% of their previous ratings relative to 104. We update after each game day.</p>
          <p>Win probability uses the net gap and home court. Neutral games have no home bonus. Injuries, transfers and betting lines are excluded. Locked probabilities are saved before game day. Points use a separate regression and can favor a different side in close games. Scores and snapshots for the initial archive are reconstructions. Replays use revised historical data.</p>
          <p>Lower log loss and Brier scores indicate better probability estimates. The log loss gap against Elo was −0.0273. Against the points model it was −0.00011, with a 95% game-day bootstrap interval of −0.00094 to +0.00068 across 5,000 draws.</p>
          <a href="https://kenpom.com/blog/stats-explained/">Possession methodology ↗</a>
        </div></details>`,
      { flush: true },
    )}</div>

    <div class="model-section">${panel(
      "New model · Replay",
      metrics(
        {
          "2025–26 · Current": experiment[2026].current,
          "2025–26 · Candidate": experiment[2026].candidate,
          "2026–27 · Current": experiment[2027].current,
          "2026–27 · Candidate": experiment[2027].candidate,
        },
        ["2025–26 · Candidate", "2026–27 · Candidate"],
      ) +
        `<details><summary>Through Dec 23, 2026 · Research only</summary><div class="model-notes">
          <p>265 win forecasts compared on 2019–25. The selected blend adds shot profiles, travel and opponent adjustments. Current-season results are historical reconstructions.</p>
          ${table(
            ["2026–27 · MAE", "Current", "Candidate"],
            ["Margin", "Total", "Team points"].map((s, i) => [
              s,
              experiment[2027].old_error[i].toFixed(2),
              experiment[2027].new_error[i].toFixed(2),
            ]),
          )}
          <a href="https://github.com/heimweh17/court-lab/blob/main/analysis/CHALLENGE.md">Study ↗</a>
        </div></details>`,
      { sub: "Research only", flush: true },
    )}</div>

    <div class="pair">
      ${panel(
        "Rotation & preseason polls",
        metrics({
          "2019–25 · Blend": [37562, 0.529059, 0.178705, 0.724908],
          "2019–25 · + Rotation shift": [37562, 0.528432, 0.178439, 0.72608],
          "2019–25 · + Polls": [37562, 0.528306, 0.178414, 0.726319],
          "2026 · Combined": [5752, 0.519489, 0.175992, 0.727051],
        }) +
          `<details><summary>162 configurations · Research only</summary><div class="model-notes"><p>Recent playing time, preseason votes and scoring pace. The 2026 season is a repeat check. The 2027 season is excluded from selection.</p><a href="https://github.com/heimweh17/court-lab/blob/main/analysis/REFINEMENT.md">Study ↗</a></div></details>`,
        { flush: true },
      )}
      ${panel(
        `Rotation study · ${rotation.trials} trials`,
        metrics({
          "2019–25 · Current": rotation.validation.Production,
          "2019–25 · Candidate": rotation.validation[rotation.winner],
          "2026 · Current": rotation.diagnostic.Production,
          "2026 · Candidate": rotation.diagnostic[rotation.winner],
        }) +
          `<details><summary>Candidate · Research only</summary><div class="model-notes"><p>${esc(rotation.winner)}. The candidate uses prior playing time, box scores and rest. Selected on 2019–25. The 2026 season is a repeat check. 2027 is excluded.</p><a href="https://github.com/heimweh17/court-lab/blob/main/analysis/rotation.md">Study ↗</a></div></details>`,
        { flush: true },
      )}
    </div>

    <div class="pair">
      ${panel(
        "Projected points",
        table(
          ["Mean error¹", "2019–25", "2026"],
          Object.entries(points.mae).map(([k, r]) => [
            k === "Court" ? "Ratings + court" : "+ Pace",
            ...r.map((n) => n.toFixed(2)),
          ]),
        ),
        { note: "¹ Absolute points per team, including overtime. Each season uses earlier seasons only." },
      )}
      ${panel(
        "Annual validation",
        metrics(Object.fromEntries(Object.entries(d.years).slice(0, -1))),
        { flush: true },
      )}
    </div>

    <div class="model-section">
      <section class="panel">
        <div class="panel-head">
          <h2 id="candTitle">124 candidates</h2>
          <div class="candidates-filters">
            <select id="family" aria-label="Model family">
              <option value="">All models</option>
              <option value="eff/">Efficiency</option>
              <option value="points/">Points</option>
              <option value="robust/">Capped efficiency</option>
              <option value="Elo/">Elo</option>
              <option value="other">Other models</option>
            </select>
            <select id="measure" aria-label="Metric">
              <option value="1">Log loss</option>
              <option value="2">Brier</option>
              <option value="3">Accuracy</option>
            </select>
          </div>
        </div>
        <div class="panel-body flush">
          <div id="study"></div>
          <details><summary>Selection &amp; parameters</summary><div class="model-notes"><p>Models competed on pooled log loss from 2019 to 2025. Each season used prior seasons only, starting in 2014. Years refer to spring. Rating labels list carryover, prior games, minimum update rate and home points. Elo labels show update size and carryover.</p></div></details>
        </div>
      </section>
    </div>`;

  function show() {
    const f = $("#family").value,
      k = +$("#measure").value;
    const rows = Object.entries(selection.validation).filter(([n]) =>
      f === "other" ? !n.includes("/") : n.startsWith(f),
    );
    rows.sort((a, b) => (a[1][k] - b[1][k]) * (k === 3 ? -1 : 1));
    $("#candTitle").textContent =
      rows.length === 124 ? "124 candidates" : `${rows.length} of 124 candidates`;
    $("#study").innerHTML = metrics(Object.fromEntries(rows));
  }
  $("#family").onchange = $("#measure").onchange = show;
  show();
}

/* ---------- ROUTER ---------- */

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

// Fast scores can disappear as soon as a new official season file takes over.
// Keep the last observed result until both official files agree on the handoff.
let lastFeed = {}, feedRequest = 0;
async function readFeed(token) {
  const request = ++feedRequest;
  const get = async (path) => {
    const res = await fetch(path, { cache: "no-store" });
    if (res.ok === false) throw Error("HTTP " + res.status);
    return res.json();
  };
  try {
    const fresh = await get("live.json");
    if (token !== rev || request !== feedRequest) return lastFeed;
    const missing = Object.keys(lastFeed).filter((id) => !fresh[id]);
    for (const [id, row] of Object.entries(fresh)) {
      if (!Array.isArray(row?.score) || !Array.isArray(row.key)) continue;
      const old = lastFeed[id];
      if (old?.final && !row.final) continue;
      if (old && Date.parse(old.at) > Date.parse(row.at)) continue;
      lastFeed[id] = row;
    }
    if (missing.length) {
      const [next, detail] = await Promise.all([get("2027.json"), get("details-2027.json")]);
      if (token !== rev || request !== feedRequest || next.through < cache["2027"].through)
        return lastFeed;
      const games = new Map(next.games.map((g) => [String(g[1]), g]));
      if (!detail.weeks || !detail.history || !next.teams) return lastFeed;
      const settled = missing.filter((id) => {
        const game = games.get(id);
        return game?.[5] != null && detail.games[id]?.[11] === true;
      });
      if (!settled.length) return lastFeed;
      cache["2027"] = next;
      cache["details-2027.json"] = detail;
      for (const id of settled) delete lastFeed[id];
    }
  } catch {
    // Cached live rows still age into Last score during an outage.
  }
  return lastFeed;
}

async function seasonDetails(path) {
  if (cache[path]) return cache[path];
  const res = await fetch(path);
  if (res.ok === false) throw Error("HTTP " + res.status);
  const detail = await res.json();
  if (!detail?.games || !Array.isArray(detail.weeks) || !Array.isArray(detail.history))
    throw Error("Invalid details payload");
  return (cache[path] = detail);
}

async function route() {
  if (main.className === "rank" && $("#sort")) {
    boardState[Y] = {
      q: $(".board input")?.value || "",
      sort: $("#sort").value,
      scrollY: window.scrollY,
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
      const prev = (cache[other] ??= await (await fetch(other + ".json")).json());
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
    if (["game", "trends", "team"].includes(page)) {
      const detail = await seasonDetails("details-" + y + ".json").catch((error) => {
        if (page !== "team") throw error;
        return null;
      });
      if (token !== rev) return;
      extra = detail;
    } else if (page === "rank") {
      extra = cache["details-" + y + ".json"] || null;
    }
    const feed = y === "2027" && ["rank", "team", "scores", "game"].includes(page)
      ? await readFeed(token) : {};
    if (token !== rev) return;
    if (cache[y] !== data) extra = cache["details-" + y + ".json"];
    season.value = Y = y;
    D = cache[y];
    T = D.teams;
    G = overlay(D.games, feed || {});
    R = Object.keys(T).sort((a, b) => T[b][8] - T[a][8]);

    const active = { map: "trends", team: "teams", game: "scores" }[page] || page;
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
      { team: "school", scores: "schedule", game: "match", compare: "predict" }[page] || page;
    window.scrollTo(0, 0);
    if (page === "model") main.innerHTML = '<div class="loading">Loading…</div>';
    await pages[page](id);
    if (rev !== token) return;

    document.title =
      (page === "game"
        ? $(".rival b").textContent + " vs " + document.querySelectorAll(".rival b")[1].textContent
        : page === "team"
          ? `#${R.indexOf(id) + 1} ${T[id][0]}`
          : $("main h1")?.textContent || "Rankings") + " · Court Lab";
  } catch (error) {
    if (token !== rev) return;
    console.error(error);
    main.className = "";
    main.innerHTML = `<div class="empty-msg on-dark"><p>Page unavailable.</p><div style="margin-top:12px;display:inline-flex;gap:10px;align-items:center"><button type="button" class="retry-btn" onclick="location.reload()">Retry</button><a href="#rank" style="color:var(--orange);text-decoration:underline;font-weight:700">Rankings →</a></div></div>`;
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

const authorModal = $("#authorModal");
$("#authorBtn")?.addEventListener("click", () => authorModal?.showModal());
$("#authorClose")?.addEventListener("click", () => authorModal?.close());
authorModal?.addEventListener("click", (e) => {
  if (e.target === authorModal) authorModal.close();
});

window.onhashchange = route;

async function refreshLive() {
  if (
    document.hidden ||
    Y !== "2027" ||
    window.offlineLogos ||
    !["rank", "school", "match", "schedule"].includes(main.className)
  )
    return;
  const token = rev;
  try {
    const feed = await readFeed(token);
    if (rev !== token) return;
    if (cache[Y] !== D) {
      D = cache[Y];
      T = D.teams;
      extra = cache["details-" + Y + ".json"];
      R = Object.keys(T).sort((a, b) => T[b][8] - T[a][8]);
    }
    G = overlay(D.games, feed || {});
    if (main.className === "schedule") {
      $("main input")?.oninput();
    } else if (main.className === "match" && !main.contains(document.activeElement)) {
      center(location.hash.split("/")[2]);
    } else if (main.className === "school" && !main.contains(document.activeElement)) {
      report(location.hash.split("/")[2]);
    } else if (main.className === "rank" && !main.contains(document.activeElement)) {
      boardState[Y] = {
        q: $(".board input")?.value || "",
        sort: $("#sort")?.value || "8",
        scrollY: window.scrollY,
      };
      rank();
    }
  } catch {
    /* Keep the most recent successful snapshot. */
  }
}

setInterval(refreshLive, 120000);
document.addEventListener("visibilitychange", () => {
  if (!document.hidden) refreshLive();
});

route();
