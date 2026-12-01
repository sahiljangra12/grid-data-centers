/* v4 (CSS custom-property URLs resolve against site.css, hence "img/..."): photography, motion and the forecast-accuracy page.
   Loaded after site.js and reuses its helpers (S, T, lin, ticks, frame, path, hoverLayer, fmt, sign, pval, css). */
document.documentElement.classList.add("js");
const REDUCED = matchMedia("(prefers-reduced-motion:reduce)").matches;
const SMALL = () => innerWidth < 760;
let CREDITS = {}, F = null;
const CAPTIONS = {
  "us-night": "The United States at night, Suomi NPP satellite, 2012",
  "servers": "Wikimedia Foundation servers", "servers-2": "Wikimedia Foundation servers",
  "powerlines-va": "230 kV power lines at blue hour, Virginia Beach, Virginia",
  "gavin": "General James M. Gavin coal plant on the Ohio River",
  "atlantic-night": "The Atlantic continents at night, Suomi NPP satellite, 2012",
  "pylon-top": "Top of a high-voltage power line pole, Sweden",
  "powerlines-de": "High-voltage power lines, Germany",
  "pylon-up": "High-voltage pylon crossing the Elbe near Hamburg"
};

/* ---------- photographs ---------- */
function imgSrc(key) { return `assets/img/${key}${SMALL() ? "-m" : ""}.jpg`; }
function creditHTML(key) {
  const c = CREDITS[key];
  if (!c || !c.ok) return "";
  const who = (c.author || "").replace(/^The original uploader was /, "").replace(/ at English Wikipedia.*$/, "").split(/\s+(?:\(|Derivative)/)[0];
  const lic = c.license_url ? `<a href="${c.license_url}">${c.license}</a>` : c.license;
  return `Photo: <a href="${c.page}">${who}</a>, ${lic}`;
}
function mountPhotos() {
  document.querySelectorAll("[data-photo]").forEach(el => {
    if (el.querySelector(":scope > .ph")) return;
    const key = el.dataset.photo, ph = document.createElement("div");
    ph.className = "ph";
    ph.innerHTML = `<img src="${imgSrc(key)}" alt="" decoding="async"${el.classList.contains("band") ? ' loading="lazy"' : ' fetchpriority="high"'}>`;
    el.prepend(ph);
    el.classList.add("photo");
    if (el.matches(".pagehead,.hero")) {
      const cr = document.createElement("p"); cr.className = "credit"; cr.dataset.key = key; el.appendChild(cr);
      if (el.matches(".pagehead")) { const cue = document.createElement("span"); cue.className = "scrollcue"; el.appendChild(cue); }
    } else if (el.matches(".band")) {
      const cr = document.createElement("p"); cr.className = "credit"; cr.dataset.key = key; el.appendChild(cr);
    }
  });
  document.querySelectorAll(".cards a[data-img]").forEach(a => a.style.setProperty("--img", `url("img/${a.dataset.img}-m.jpg")`));
  document.querySelectorAll(".step-img[data-img]").forEach(d => {
    if (!d.querySelector("img")) d.innerHTML = `<img src="assets/img/${d.dataset.img}-m.jpg" alt="" loading="lazy">`;
  });
}
function fillCredits() {
  document.querySelectorAll(".credit[data-key]").forEach(c => c.innerHTML = creditHTML(c.dataset.key));
  const used = [...new Set([...document.querySelectorAll("[data-photo],[data-img]")].map(e => e.dataset.photo || e.dataset.img))];
  const foot = document.querySelector("footer");
  if (!foot || !used.length || document.querySelector(".credits")) return;
  const box = document.createElement("section"); box.className = "credits";
  box.innerHTML = "<h4>Photographs on this page</h4><ul>" + used.filter(k => CREDITS[k] && CREDITS[k].ok).map(k => {
    return `<li>${CAPTIONS[k] || CREDITS[k].file} &mdash; ${creditHTML(k).replace("Photo: ", "")}</li>`;
  }).join("") + "</ul>";
  foot.before(box);
}

/* ---------- motion ---------- */
let io;
function tagReveals() {
  const sel = ["section.block h2", "section.block .takeaway", "section.block>p", ".split>.text>p", ".split>div>.chart-title",
    ".figures>div", ".cards>a", ".keylist li", ".terms>div", ".bignums>div", ".step", ".timeline li", ".verdict",
    ".method>div", ".two>div", ".band blockquote", ".explain", ".tablecap", ".tablewrap", ".calc", ".btns"].join(",");
  document.querySelectorAll(sel).forEach((el, i) => {
    if (el.classList.contains("rv")) return;
    el.classList.add("rv");
    const sib = el.parentElement ? [...el.parentElement.children].indexOf(el) : 0;
    el.style.transitionDelay = Math.min(sib, 6) * 70 + "ms";
    io.observe(el);
  });
}
function countUp(el) {
  if (el.dataset.counted || REDUCED) return;
  const txt = el.textContent.trim(), m = txt.match(/^([+−-]?)(\d[\d,]*\.?\d*)([^\d]*)$/);
  if (!m) return;
  el.dataset.counted = 1;
  const target = parseFloat(m[2].replace(/,/g, "")), dec = (m[2].split(".")[1] || "").length, comma = m[2].includes(",");
  const t0 = performance.now(), dur = 1400;
  const step = t => {
    const k = Math.min(1, (t - t0) / dur), e = 1 - Math.pow(1 - k, 3), v = target * e;
    el.textContent = m[1] + (comma ? v.toLocaleString("en-US", { minimumFractionDigits: dec, maximumFractionDigits: dec }) : v.toFixed(dec)) + m[3];
    if (k < 1) requestAnimationFrame(step); else el.textContent = txt;
  };
  requestAnimationFrame(step);
}
function drawIn(chart) {
  if (chart.dataset.drawn || REDUCED) return;
  const svg = chart.querySelector("svg"); if (!svg) return;
  chart.dataset.drawn = 1;
  svg.querySelectorAll('path[fill="none"]').forEach(p => {
    const L = p.getTotalLength ? p.getTotalLength() : 0; if (!L || p.getAttribute("stroke-dasharray")) return;
    p.style.strokeDasharray = L; p.style.strokeDashoffset = L;
  });
  svg.querySelectorAll("rect").forEach(r => { if (r.getAttribute("fill") !== "transparent" && +r.getAttribute("height") < 60) { r.classList.add("bar"); r.style.transform = "scaleX(0)"; } });
  chart.classList.add("drawing");
  requestAnimationFrame(() => requestAnimationFrame(() => {
    svg.querySelectorAll('path[fill="none"]').forEach(p => { if (p.style.strokeDashoffset) p.style.strokeDashoffset = 0; });
    svg.querySelectorAll("rect.bar").forEach(r => r.style.transform = "scaleX(1)");
  }));
  setTimeout(() => svg.querySelectorAll('path[fill="none"]').forEach(p => { p.style.strokeDasharray = ""; p.style.strokeDashoffset = ""; }), 2100);
}
function onScroll() {
  const h = document.documentElement, max = h.scrollHeight - innerHeight;
  const bar = document.querySelector(".progress"); if (bar) bar.style.transform = `scaleX(${max > 0 ? scrollY / max : 0})`;
  if (REDUCED) return;
  document.querySelectorAll(".pagehead.photo .ph img,.hero.photo .ph img").forEach(img => { if (scrollY < innerHeight * 1.2) img.parentElement.style.transform = `translateY(${scrollY * 0.28}px)`; });
  document.querySelectorAll(".band .ph").forEach(ph => {
    const r = ph.parentElement.getBoundingClientRect();
    if (r.bottom > 0 && r.top < innerHeight) ph.style.transform = `translateY(${(r.top + r.height / 2 - innerHeight / 2) * -0.12}px)`;
  });
}
function startMotion() {
  io = new IntersectionObserver(es => es.forEach(e => {
    if (!e.isIntersecting) return;
    const el = e.target;
    if (el.classList.contains("rv")) el.classList.add("in");
    if (el.classList.contains("chart")) drawIn(el);
    el.querySelectorAll && el.querySelectorAll(".figures b,.stats b,.keylist b,.bignums b,.cards b,.step-body .big").forEach(countUp);
    if (el.matches && el.matches(".figures b,.stats b,.bignums b,.cards b,.step-body .big")) countUp(el);
    io.unobserve(el);
  }), { rootMargin: "0px 0px -8% 0px", threshold: 0.08 });
  tagReveals();
  document.querySelectorAll(".chart").forEach(c => io.observe(c));
  const bar = document.createElement("div"); bar.className = "progress"; document.body.appendChild(bar);
  addEventListener("scroll", onScroll, { passive: true }); onScroll();
}

/* ---------- forecast-accuracy page ---------- */
const NAMES = { DOM: "Dominion (Virginia)", AEP: "AEP (Ohio and Appalachia)", PL: "PPL (Pennsylvania)", APS: "Allegheny Power", PS: "PSEG (New Jersey)", COMED: "ComEd (Chicago)", ATSI: "FirstEnergy Ohio", BGE: "Baltimore Gas and Electric", PECO: "PECO (Philadelphia)", AE: "Atlantic City Electric", DAYTON: "Dayton", DPL: "Delmarva", DLCO: "Duquesne", DEOK: "Duke Ohio and Kentucky", EKPC: "East Kentucky", METED: "Met-Ed", JCPL: "Jersey Central", PEPCO: "Pepco", PENLC: "Penelec" };
const fst = { pathZone: "DOM", evZone: "DOM" };
const get = (o, p) => p.split(".").reduce((a, k) => a == null ? a : a[k], o);
function fv() {
  document.querySelectorAll("[data-fv]").forEach(e => {
    const [p, f = "1"] = e.dataset.fv.split("|"), v = get(F, p);
    if (v == null) return;
    e.textContent = f === "p" ? pval(v) : f[0] === "s" ? sign(v, +f.slice(1)) : f[0] === "a" ? fmt(Math.abs(v), +f.slice(1)) : f === "pct" ? fmt(100 * v, 0) : fmt(v, +f);
  });
}
function drawPaths() {
  const host = document.getElementById("c-fpaths"); if (!host) return;
  pressGroup(document.getElementById("fpaths-zone"), [["DOM", "Dominion"], ["AEP", "AEP"]], fst.pathZone, k => { fst.pathZone = k; host.dataset.drawn = ""; drawPaths(); drawIn(host); });
  const P = F.paths[fst.pathZone], m = { t: 18, r: 110, b: 34, l: 54 }, { svg, W, H } = frame(host, Math.max(300, Math.min(460, host.clientWidth * 0.6)));
  const all = P.metered_twh.concat(...P.forecasts.map(f => f.twh)), lo = Math.min(...all) * 0.985, hi = Math.max(...all) * 1.01;
  const x = lin(2019, 2025, m.l, W - m.r), y = lin(lo, hi, H - m.b, m.t);
  yAxis(svg, y, ticks(lo, hi, 5), m.l, W - m.r, v => fmt(v, 0));
  T(svg, m.l - 8, m.t - 6, "TWh", { "text-anchor": "end" });
  const ystep = W < 560 ? 2 : 1;
  for (let t = 2019; t <= 2025; t += ystep) T(svg, x(t), H - m.b + 20, t, { "text-anchor": "middle" });
  P.forecasts.forEach(f => S("path", { d: path(f.years.map((t, i) => [x(t), y(f.twh[i])])), fill: "none", stroke: f.adjusted ? css("--hot") : "#6e6e6e", "stroke-width": f.adjusted ? 2.2 : 1.4, opacity: f.adjusted ? 1 : .85 }, svg));
  S("path", { d: path(P.years.map((t, i) => [x(t), y(P.metered_twh[i])])), fill: "none", stroke: css("--ink"), "stroke-width": 3.2 }, svg);
  P.years.forEach((t, i) => S("circle", { cx: x(t), cy: y(P.metered_twh[i]), r: 4, fill: css("--ink") }, svg));
  const labs = [{ y: y(P.metered_twh[P.metered_twh.length - 1]), t: "Metered", cls: "lab" }];
  P.forecasts.forEach(f => { if (f.years[f.years.length - 1] === 2025 && [2019, 2021, 2023].includes(f.vintage)) labs.push({ y: y(f.twh[f.twh.length - 1]), t: `${f.vintage} forecast`, col: f.adjusted ? css("--hot") : "#9a9a9a" }); });
  labs.sort((a, b) => a.y - b.y); for (let i = 1; i < labs.length; i++) if (labs[i].y - labs[i - 1].y < 16) labs[i].y = labs[i - 1].y + 16;
  labs.forEach(l => T(svg, W - m.r + 10, l.y + 4, l.t, l.cls ? { class: l.cls } : { style: `fill:${l.col};font-size:12px` }));
  hoverLayer(svg, m.l, W - m.r, m.t, H - m.b, 7, i => x(2019 + i), i => {
    const t = 2019 + i, mi = P.years.indexOf(t);
    return `<b>${NAMES[fst.pathZone]}, ${t}</b><br>Metered: ${fmt(P.metered_twh[mi], 1)} TWh<br>` + P.forecasts.filter(f => f.years.includes(t) && f.vintage < t).map(f => `<em>${f.vintage} forecast${f.adjusted ? " (adjusted)" : ""}:</em> ${fmt(f.twh[f.years.indexOf(t)], 1)}`).join("<br>");
  });
}
function drawEvent() {
  const host = document.getElementById("c-fevent"); if (!host) return;
  pressGroup(document.getElementById("fevent-zone"), [["DOM", "Dominion"], ["AEP", "AEP"]], fst.evZone, k => { fst.evZone = k; host.dataset.drawn = ""; drawEvent(); drawIn(host); });
  const E = F.event_study[fst.evZone], ks = Object.keys(E.coef).map(Number).concat([-1]).sort((a, b) => a - b);
  const b = k => k === -1 ? 0 : 100 * E.coef[k], band = (k, j) => k === -1 ? 0 : 100 * E.placebo_90[k][j];
  const m = { t: 18, r: 18, b: 44, l: 54 }, { svg, W, H } = frame(host, Math.max(280, Math.min(400, host.clientWidth * 0.55)));
  const vals = ks.flatMap(k => [b(k), band(k, 0), band(k, 1)]), lo = Math.min(...vals) - 2, hi = Math.max(...vals) + 2;
  const x = lin(ks[0] - .4, ks[ks.length - 1] + .4, m.l, W - m.r), y = lin(lo, hi, H - m.b, m.t);
  yAxis(svg, y, ticks(lo, hi, 5), m.l, W - m.r, v => sign(v, 0));
  S("path", { d: path(ks.map(k => [x(k), y(band(k, 1))])) + path(ks.slice().reverse().map(k => [x(k), y(band(k, 0))])).replace("M", "L") + "Z", fill: css("--band") }, svg);
  S("line", { x1: m.l, x2: W - m.r, y1: y(0), y2: y(0), stroke: css("--zero") }, svg);
  S("line", { x1: x(-.5), x2: x(-.5), y1: m.t, y2: H - m.b, stroke: "#8a8a8a", "stroke-dasharray": "3 4" }, svg);
  T(svg, x(-.5) + 8, m.t + 12, "Adjustments begin");
  ks.forEach((k, i) => { if (W >= 560 || i % 2 === 0) T(svg, x(k), H - m.b + 20, E.first_vintage + k, { "text-anchor": "middle" }); });
  T(svg, (m.l + W - m.r) / 2, H - 6, "Forecast vintage (January of year)", { "text-anchor": "middle" });
  S("path", { d: path(ks.map(k => [x(k), y(b(k))])), fill: "none", stroke: css("--hot"), "stroke-width": 2.4 }, svg);
  ks.forEach(k => S("circle", { cx: x(k), cy: y(b(k)), r: 5, fill: css("--hot"), stroke: css("--bg"), "stroke-width": 2 }, svg));
  hoverLayer(svg, x(ks[0]), x(ks[ks.length - 1]), m.t, H - m.b, ks.length, i => x(ks[i]), i => {
    const k = ks[i]; return `<b>${E.first_vintage + k} forecast</b><br>${NAMES[fst.evZone]}: ${sign(b(k), 1)} pts<br><em>Middle 90% of other zones: ${sign(band(k, 0), 1)} to ${sign(band(k, 1), 1)}</em>`;
  });
}
function drawPreview() {
  const host = document.getElementById("c-fpreview"); if (!host) return;
  const rows = F.preview_2026.rows, m = { t: 20, r: 26, b: 48, l: 54 }, { svg, W, H } = frame(host, Math.max(300, Math.min(440, host.clientWidth * 0.6)));
  const xs = rows.map(r => r.adj_share_2026_pct), ys = rows.map(r => r.gap_pct);
  const x = lin(-0.5, Math.max(...xs) + 1, m.l, W - m.r), y = lin(Math.min(...ys) - 1, Math.max(...ys) + 1, H - m.b, m.t);
  const lo = F.preview_2026.mean_gap_unadjusted - 2 * F.preview_2026.sd_gap_unadjusted, hi = F.preview_2026.mean_gap_unadjusted + 2 * F.preview_2026.sd_gap_unadjusted;
  S("rect", { x: m.l, y: y(hi), width: W - m.r - m.l, height: y(lo) - y(hi), fill: "#1b1b1b" }, svg);
  T(svg, W - m.r - 6, y(hi) - 6, "Normal range for zones without adjustments", { "text-anchor": "end", style: "font-size:12px" });
  yAxis(svg, y, ticks(Math.min(...ys) - 1, Math.max(...ys) + 1, 5), m.l, W - m.r, v => sign(v, 0));
  for (const t of ticks(0, Math.max(...xs), 6)) T(svg, x(t), H - m.b + 20, t + "%", { "text-anchor": "middle" });
  T(svg, (m.l + W - m.r) / 2, H - 8, "Large-load adjustment PJM added for 2026, share of forecast peak", { "text-anchor": "middle" });
  S("line", { x1: m.l, x2: W - m.r, y1: y(0), y2: y(0), stroke: css("--zero") }, svg);
  rows.forEach(r => {
    const hot = r.adj_share_2026_pct >= 5;
    const c = S("circle", { cx: x(r.adj_share_2026_pct), cy: y(r.gap_pct), r: hot ? 8 : 5, fill: hot ? css("--hot") : "#8a8a8a", stroke: css("--bg"), "stroke-width": 2, style: "cursor:pointer" }, svg);
    if (hot || Math.abs(r.gap_pct) > 1.8) T(svg, x(r.adj_share_2026_pct) + (hot ? 12 : 8), y(r.gap_pct) + 4, hot ? NAMES[r.zone].split(" (")[0] : r.zone, { class: hot ? "lab" : "" });
    c.addEventListener("pointermove", ev => showTip(`<b>${NAMES[r.zone] || r.zone}</b><br>PJM forecast for 2026: ${sign(r.forecast_growth_pct, 1)}%<br>Metered, Jan–Oct: ${sign(r.metered_growth_pct, 1)}%<br><em>Gap ${sign(r.gap_pct, 1)} pts · adjustment ${fmt(r.adj_share_2026_pct, 1)}% of peak</em>`, ev));
    c.addEventListener("pointerleave", hideTip);
  });
}
function drawRTO() {
  const host = document.getElementById("c-frto"); if (!host) return;
  const A = F.rto_adjustments_mw, vs = Object.keys(A).map(Number).sort(), m = { t: 18, r: 92, b: 34, l: 58 };
  const { svg, W, H } = frame(host, Math.max(280, Math.min(420, host.clientWidth * 0.55)));
  const yrs = [...new Set(vs.flatMap(v => Object.keys(A[v]).map(Number)))].sort((a, b) => a - b);
  const hi = Math.max(...vs.flatMap(v => Object.values(A[v]))), lo = Math.min(0, ...vs.flatMap(v => Object.values(A[v])));
  const x = lin(yrs[0], yrs[yrs.length - 1], m.l, W - m.r), y = lin(lo, hi * 1.05, H - m.b, m.t);
  yAxis(svg, y, ticks(lo, hi, 5), m.l, W - m.r, v => fmt(v / 1000, 0) + " GW");
  for (let t = yrs[0]; t <= yrs[yrs.length - 1]; t += W < 560 ? 4 : 2) T(svg, x(t), H - m.b + 20, t, { "text-anchor": "middle" });
  vs.forEach((v, i) => {
    const pts = Object.entries(A[v]).map(([t, mw]) => [x(+t), y(mw)]).sort((a, b) => a[0] - b[0]);
    const k = i / (vs.length - 1), col = v >= 2024 ? css("--hot") : `rgb(${110 + 80 * k},${110 + 30 * k},${110 - 30 * k})`;
    S("path", { d: path(pts), fill: "none", stroke: col, "stroke-width": v >= 2025 ? 2.6 : 1.5 }, svg);
    if (v >= 2023 || v === 2019) { const last = pts[pts.length - 1]; T(svg, W - m.r + 8, last[1] + 4, `${v} forecast`, { style: `fill:${col};font-size:12px` }); }
  });
  hoverLayer(svg, m.l, W - m.r, m.t, H - m.b, yrs.length, i => x(yrs[i]), i => `<b>Adjustments for ${yrs[i]}</b><br>` + vs.filter(v => A[v][yrs[i]] != null).map(v => `${v} forecast: ${fmt(A[v][yrs[i]] / 1000, 1)} GW`).join("<br>"));
}
function forecastTables() {
  const rb = F.robustness, P = F.primary, G = F.growth_test;
  const row = (n, b, p, note) => `<tr><td>${n}</td><td class="num">${fmt(b, 2)}</td><td class="num">${pcell(p)}</td><td>${note}</td></tr>`;
  const t = document.getElementById("tbl-frob");
  if (t) t.innerHTML = "<thead><tr><th>Specification</th><th>Coefficient</th><th>p (placebo)</th><th>How to read it</th></tr></thead><tbody>" + [
    row("Pre-specified: adjustment dose, energy", P.beta, P.p_ri, "Negative, but see the event study: Dominion's baseline was moving."),
    row("Binary: adjustment of 5% or more", rb.binary_5pct.beta, rb.binary_5pct.p_ri, "Same sign"),
    row("Summer peak instead of energy", rb.peak_outcome.beta, rb.peak_outcome.p_ri, "Same sign, weather-sensitive"),
    row("Drop zones with unstable offsets", rb.drop_unstable_offsets_except_hot.beta, rb.drop_unstable_offsets_except_hot.p_ri, rb.drop_unstable_offsets_except_hot.dropped.join(", ") + " dropped"),
    row("Horizons up to 3 years", rb.horizon_0_to_3.beta, rb.horizon_0_to_3.p_ri, "Same sign"),
    row("Exclude 2020 (COVID year)", rb.exclude_2020_target.beta, rb.exclude_2020_target.p_ri, "Same sign"),
    row("Growth errors (offset-free)", G.beta, G.p_ri, "<b>No over-prediction</b>: the test that does not rely on each zone's history"),
  ].join("") + "</tbody>";
  const t2 = document.getElementById("tbl-fprev");
  if (t2) t2.innerHTML = "<thead><tr><th>Zone</th><th>Adjustment, % of peak</th><th>Forecast growth</th><th>Metered, Jan–Oct</th><th>Gap, pts</th></tr></thead><tbody>" +
    F.preview_2026.rows.slice().sort((a, b) => b.adj_share_2026_pct - a.adj_share_2026_pct).map(r => `<tr><td>${NAMES[r.zone] || r.zone}</td><td class="num">${fmt(r.adj_share_2026_pct, 1)}</td><td class="num">${sign(r.forecast_growth_pct, 1)}%</td><td class="num">${sign(r.metered_growth_pct, 1)}%</td><td class="num">${sign(r.gap_pct, 1)}</td></tr>`).join("") + "</tbody>";
}
function drawForecast() { if (!F) return; drawPaths(); drawEvent(); drawPreview(); drawRTO(); }

/* ---------- start ---------- */
mountPhotos();
fetch("assets/img/credits.json").then(r => r.json()).then(j => { CREDITS = j; fillCredits(); }).catch(() => {});
const needF = document.querySelector("[data-fv],#c-fpaths,#c-fpreview");
const fReady = needF ? fetch("data/forecast.json", { cache: "no-cache" }).then(r => r.json()).then(j => { F = j; fv(); forecastTables(); drawForecast(); }).catch(e => console.error(e)) : Promise.resolve();
const whenReady = new Promise(res => {
  if (document.documentElement.classList.contains("ready")) return res();
  new MutationObserver((_, o) => { if (document.documentElement.classList.contains("ready")) { o.disconnect(); res(); } }).observe(document.documentElement, { attributes: true });
  setTimeout(res, 4000);
});
Promise.all([whenReady, fReady]).then(() => requestAnimationFrame(startMotion));
let fw = innerWidth; addEventListener("resize", () => { if (innerWidth === fw) return; fw = innerWidth; clearTimeout(drawForecast.t); drawForecast.t = setTimeout(drawForecast, 200); });
