const $ = (sel, el = document) => el.querySelector(sel);
const $$ = (sel, el = document) => [...el.querySelectorAll(sel)];
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
const pct = (p) => `${Math.round(p * 100)} %`;
const nf = (n) => Number(n).toLocaleString("fr-FR");
const MONTHS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"];
const DAYS = ["lun.", "mar.", "mer.", "jeu.", "ven.", "sam.", "dim."];

let META = null;

async function api(path, options) {
  const r = await fetch(path, options);
  const body = await r.json().catch(() => ({}));
  if (!r.ok) {
    const detail = Array.isArray(body.detail) ? body.detail.map((d) => d.msg).join(" ; ") : body.detail;
    throw new Error(detail || `Erreur ${r.status}`);
  }
  return body;
}

const monthLabel = (ym) => {
  const [y, m] = ym.split("-").map(Number);
  return `${MONTHS[m - 1]} ${y}`;
};
const dayLabel = (iso) => new Date(`${iso}T12:00:00`).toLocaleDateString("fr-FR", { weekday: "long", day: "numeric", month: "long", year: "numeric" });

/* ---------- onglets ---------- */

function setupTabs() {
  const tabs = $$('[role="tab"]');
  const show = (tab) => {
    tabs.forEach((t) => {
      const on = t === tab;
      t.setAttribute("aria-selected", on);
      t.tabIndex = on ? 0 : -1;
      $(`#${t.getAttribute("aria-controls")}`).hidden = !on;
    });
    if (tab.id === "tab-model") renderModel();
  };
  tabs.forEach((t, i) => {
    t.addEventListener("click", () => show(t));
    t.addEventListener("keydown", (e) => {
      const d = e.key === "ArrowRight" ? 1 : e.key === "ArrowLeft" ? -1 : 0;
      if (d) {
        const next = tabs[(i + d + tabs.length) % tabs.length];
        next.focus();
        show(next);
      }
    });
  });
}

/* ---------- rendu d'une prédiction ---------- */

function level(risk) {
  const base = META.metrics.base_rate_test;
  if (risk >= base * 1.5) return { cls: "is-high", text: "ÉLEVÉ" };
  if (risk <= base * 0.7) return { cls: "is-low", text: "FAIBLE" };
  return { cls: "", text: "MOYEN" };
}

function board(flight, risk) {
  const lv = level(risk);
  const base = META.metrics.base_rate_test;
  const number = flight.number ? `${flight.carrier} ${flight.number}` : flight.carrier;
  return `
    <div class="board" role="group" aria-label="Résultat">
      <div class="board__head" aria-hidden="true"><span>Heure</span><span>Destination</span><span>Vol</span><span>Risque de retard</span></div>
      <div class="board__row">
        <div><span class="flap">${esc(flight.dep)}</span></div>
        <div class="board__dest">
          <span class="flap">${esc(flight.dest)} ${esc((flight.dest_city || "").split(",")[0].toUpperCase())}</span>
          <div class="board__sub">depuis ${esc(flight.origin)} ${esc(flight.origin_city)}, ${esc(flight.carrier_name)}, ${esc(dayLabel(flight.date))}, arrivée prévue ${esc(flight.arr)}</div>
        </div>
        <div><span class="flap">${esc(number)}</span></div>
        <div class="status ${lv.cls}"><span class="flap">${pct(risk)} ${lv.text}</span></div>
      </div>
      <div class="gauge" role="img" aria-label="Risque ${pct(risk)}, moyenne des vols ${pct(base)}">
        <span class="gauge__mark" style="left:${Math.min(risk, 1) * 100}%"></span>
        <span class="gauge__avg" style="left:${base * 100}%">moyenne ${pct(base)}</span>
      </div>
      <p class="board__legend">Probabilité d'arriver avec 15 minutes de retard ou plus.</p>
    </div>`;
}

function factors(list) {
  const max = Math.max(...list.map((f) => Math.abs(f.effect)), 0.01);
  const rows = list
    .map((f) => {
      const w = (Math.abs(f.effect) / max) * 50;
      const dir = f.effect >= 0 ? "up" : "down";
      const word = f.effect >= 0 ? "augmente" : "diminue";
      return `<li>
        <span><span class="factor__label">${esc(f.label)}</span><span class="factor__value">${esc(f.value)}</span></span>
        <span class="effect" role="img" aria-label="${word} le risque"><span class="${dir}" style="width:${w}%"></span></span>
      </li>`;
    })
    .join("");
  return `<section class="panel">
      <h3>Pourquoi ce risque</h3>
      <ul class="factors">${rows}</ul>
      <p class="effect-key"><b>← diminue le risque</b><b>augmente le risque →</b></p>
    </section>`;
}

function outcome(o, risk) {
  let big;
  let line;
  if (o.cancelled) {
    big = "ANNULÉ";
    line = "Le vol a été annulé. Le modèle prédit les retards, pas les annulations.";
  } else {
    const d = o.arr_delay;
    big = d >= 15 ? `+${d} min` : d > 0 ? `+${d} min` : d === 0 ? "à l'heure" : `${d} min`;
    const lv = level(risk).text;
    const phrases = {
      true: { "ÉLEVÉ": "Retard réel : le modèle voyait un risque élevé.", MOYEN: "Retard réel, pour un risque proche de la moyenne.", FAIBLE: "Retard réel, alors que le modèle voyait un risque faible." },
      false: { "ÉLEVÉ": "Arrivé à l'heure, malgré un risque élevé.", MOYEN: "Arrivé à l'heure, pour un risque proche de la moyenne.", FAIBLE: "Arrivé à l'heure, comme le laissait penser un risque faible." },
    };
    line = phrases[Boolean(o.late)][lv];
  }
  const causes = o.causes.length
    ? `<ul class="causes">${o.causes.map((c) => `<li>${esc(c.cause)} : ${c.minutes} min</li>`).join("")}</ul>`
    : "";
  return `<section class="panel">
      <h3>Ce qui s'est vraiment passé</h3>
      <div class="outcome"><span class="outcome__big">${esc(big)}</span><span class="muted">à l'arrivée${o.dep_delay != null ? `, ${o.dep_delay >= 0 ? "+" : ""}${o.dep_delay} min au départ` : ""}</span></div>
      <p class="verdict">${esc(line)}</p>
      ${causes ? `<p class="muted">Causes déclarées par la compagnie :</p>${causes}` : ""}
    </section>`;
}

async function showReal(path) {
  const box = $("#real-result");
  box.innerHTML = `<p class="empty">Calcul…</p>`;
  try {
    const r = await api(path);
    box.innerHTML = board(r.flight, r.risk) + factors(r.factors) + outcome(r.outcome, r.risk);
    box.scrollIntoView({ behavior: "smooth", block: "start" });
  } catch (err) {
    box.innerHTML = `<p class="error">${esc(err.message)}</p>`;
  }
}

/* ---------- recherche ---------- */

function setupSearch() {
  const form = $("#search");
  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const data = Object.fromEntries(new FormData(form));
    const q = new URLSearchParams({ date: data.date });
    for (const k of ["carrier", "origin", "dest", "number"]) if (data[k]) q.set(k, data[k].trim().toUpperCase());
    const box = $("#results");
    $("#real-result").innerHTML = "";
    try {
      const r = await api(`/api/flights?${q}`);
      if (!r.flights.length) {
        box.innerHTML = `<p class="empty">Aucun vol trouvé ce jour-là avec ces critères.</p>`;
        return;
      }
      box.innerHTML =
        `<ul class="list">${r.flights
          .map(
            (f) => `<li><button type="button" data-id="${f.id}">
              <span class="time">${esc(f.dep)}</span>
              <span class="flightno">${esc(f.carrier)} ${f.number ?? ""}</span>
              <span>${esc(f.origin)} → ${esc(f.dest)} <span class="muted">${esc((f.dest_city || "").split(",")[0])}</span></span>
              <span class="muted">${esc(f.carrier_name)}</span>
            </button></li>`,
          )
          .join("")}</ul>` + (r.count >= 40 ? `<p class="muted">Les 40 premiers vols de la journée. Précise la recherche pour en voir d'autres.</p>` : "");
    } catch (err) {
      box.innerHTML = `<p class="error">${esc(err.message)}</p>`;
    }
  });
  $("#results").addEventListener("click", (e) => {
    const b = e.target.closest("[data-id]");
    if (b) showReal(`/api/flights/${b.dataset.id}`);
  });
  $$("[data-random]").forEach((b) =>
    b.addEventListener("click", () => {
      $("#results").innerHTML = "";
      const late = b.dataset.random;
      showReal(`/api/flights/random${late ? `?late=${late}` : ""}`);
    }),
  );
}

/* ---------- et si ---------- */

function setupWhatIf() {
  const form = $("#whatif");
  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const data = Object.fromEntries(new FormData(form));
    for (const k of ["origin", "dest"]) data[k] = data[k].trim().toUpperCase();
    const box = $("#whatif-result");
    box.innerHTML = `<p class="empty">Calcul…</p>`;
    try {
      const r = await api("/api/predict", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(data) });
      const note =
        r.carrier_on_route === 0
          ? `<p class="muted">${esc(r.flight.carrier_name)} n'a pas opéré cette route ces derniers mois : l'estimation reste théorique.</p>`
          : "";
      box.innerHTML = board(r.flight, r.risk) + note + factors(r.factors);
    } catch (err) {
      box.innerHTML = `<p class="error">${esc(err.message)}</p>`;
    }
  });
}

/* ---------- le modèle ---------- */

let modelDone = false;

async function renderModel() {
  if (modelDone) return;
  modelDone = true;
  const box = $("#model");
  box.innerHTML = `<p class="empty">Chargement…</p>`;
  const { stats: s, metrics: m } = await api("/api/stats");
  const auc = m.model.roc_auc;
  const base = m.baseline_carrier_hour.roc_auc;
  box.innerHTML = `
    <div class="prose">
      <h2>Ce que fait le modèle</h2>
      <p>Il estime la probabilité qu'un vol arrive avec <strong>15 minutes de retard ou plus</strong>, la définition officielle aux États-Unis.
      Il n'utilise que ce qui est connu à l'avance, dès que les horaires sont publiés : compagnie, aéroports, heure, jour, distance,
      trafic prévu à l'aéroport, rang du vol dans la journée de l'avion, proximité d'un jour férié. Pas la météo du jour, ni le retard du vol précédent.</p>
      <p>Entraînement sur ${m.months.train.length} mois (${monthLabel(m.months.train[0])} à ${monthLabel(m.months.train.at(-1))}, ${nf(m.rows.train)} vols),
      réglage sur ${monthLabel(m.months.valid)}, puis test sur <strong>${monthLabel(m.months.test)}</strong> : ${nf(m.rows.test)} vols que le modèle n'a jamais vus.</p>
    </div>
    <div class="kpis">
      <div class="kpi"><div class="kpi__value">${auc.toFixed(3)}</div><div class="kpi__label">AUC du modèle (0,5 = hasard, 1 = parfait)</div></div>
      <div class="kpi"><div class="kpi__value">${base.toFixed(3)}</div><div class="kpi__label">AUC d'une règle simple : taux de retard de la compagnie à cette heure</div></div>
      <div class="kpi"><div class="kpi__value">${pct(m.base_rate_test)}</div><div class="kpi__label">des vols du mois de test sont arrivés en retard</div></div>
      <div class="kpi"><div class="kpi__value">${pct(m.top10_late_rate)}</div><div class="kpi__label">en retard parmi les 10 % de vols jugés les plus risqués</div></div>
    </div>
    <h3>Les probabilités sont-elles justes ?</h3>
    <p class="muted">Les vols du mois de test, rangés en 10 groupes du moins risqué au plus risqué : risque annoncé et taux de retard réel.</p>
    ${reliabilityChart(m.reliability)}
    <h3>Retards selon l'heure de départ (${monthLabel(m.months.test)})</h3>
    ${hourChart(s.by_hour)}
    <h3>Ce qui compte le plus pour le modèle</h3>
    ${importanceChart(s.importance)}
    <h3>Causes des retards déclarées par les compagnies</h3>
    ${causesChart(s.causes)}
    <div class="prose">
      <h2>Limites</h2>
      <ul>
        <li>Une bonne part des retards vient de la météo et d'incidents du jour même : aucune information connue à l'avance ne peut les prévoir. Le modèle classe les vols par risque ; il ne dit pas lequel sera en retard.</li>
        <li>Seulement les vols intérieurs américains des compagnies qui déclarent leurs données au ministère des Transports.</li>
        <li>Le mode « Imaginer un vol » remplace le trafic et la journée de l'avion par leurs valeurs habituelles.</li>
      </ul>
    </div>`;
}

function reliabilityChart(rows) {
  const W = 640, H = 230, L = 44, B = 30, T = 10;
  const max = Math.max(...rows.flatMap((r) => [r.predicted, r.observed])) * 1.1;
  const x = (i) => L + ((W - L - 10) / rows.length) * (i + 0.5);
  const y = (v) => T + (H - T - B) * (1 - v / max);
  const bw = ((W - L - 10) / rows.length) * 0.34;
  const ticks = [0, 0.2, 0.4, 0.6, 0.8].filter((t) => t <= max);
  return `<svg class="chart" viewBox="0 0 ${W} ${H}" role="img" aria-label="Risque annoncé et taux réel par groupe de vols">
    ${ticks.map((t) => `<line x1="${L}" x2="${W - 10}" y1="${y(t)}" y2="${y(t)}" stroke="#d7dde5"/><text x="${L - 8}" y="${y(t) + 4}" text-anchor="end">${t * 100} %</text>`).join("")}
    ${rows
      .map(
        (r, i) => `<rect x="${x(i) - bw - 1}" y="${y(r.predicted)}" width="${bw}" height="${y(0) - y(r.predicted)}" fill="#8f9bb0" rx="2"><title>annoncé ${pct(r.predicted)}</title></rect>
        <rect x="${x(i) + 1}" y="${y(r.observed)}" width="${bw}" height="${y(0) - y(r.observed)}" fill="#d9480f" rx="2"><title>réel ${pct(r.observed)}</title></rect>
        <text x="${x(i)}" y="${H - 10}" text-anchor="middle">${i + 1}</text>`,
      )
      .join("")}
  </svg>
  <p class="legend"><span><i style="background:#8f9bb0"></i>risque annoncé</span><span><i style="background:#d9480f"></i>taux de retard réel</span><span>groupes 1 à 10, du moins risqué au plus risqué</span></p>`;
}

function hourChart(rows) {
  const W = 640, H = 220, L = 44, B = 28, T = 10;
  const hours = rows.filter((r) => r.dep_hour >= 5);
  const max = Math.max(...hours.map((r) => r.observed)) * 1.15;
  const step = (W - L - 10) / hours.length;
  const y = (v) => T + (H - T - B) * (1 - v / max);
  const ticks = [0, 0.1, 0.2, 0.3, 0.4, 0.5].filter((t) => t <= max);
  return `<svg class="chart" viewBox="0 0 ${W} ${H}" role="img" aria-label="Taux de retard par heure de départ">
    ${ticks.map((t) => `<line x1="${L}" x2="${W - 10}" y1="${y(t)}" y2="${y(t)}" stroke="#d7dde5"/><text x="${L - 8}" y="${y(t) + 4}" text-anchor="end">${Math.round(t * 100)} %</text>`).join("")}
    ${hours
      .map((r, i) => {
        const cx = L + step * i + step / 2;
        return `<rect x="${cx - step * 0.32}" y="${y(r.observed)}" width="${step * 0.64}" height="${y(0) - y(r.observed)}" fill="#16223a" rx="2"><title>${r.dep_hour} h : ${pct(r.observed)} en retard (${nf(r.flights)} vols)</title></rect>
          ${r.dep_hour % 3 === 0 ? `<text x="${cx}" y="${H - 9}" text-anchor="middle">${r.dep_hour} h</text>` : ""}`;
      })
      .join("")}
  </svg>`;
}

function hbars(items, label, value, fmt, color) {
  const max = Math.max(...items.map(value));
  const W = 640, row = 30, L = 250;
  const H = items.length * row + 6;
  return `<svg class="chart" viewBox="0 0 ${W} ${H}" role="img">
    ${items
      .map((it, i) => {
        const w = ((W - L - 60) * value(it)) / max;
        return `<text x="${L - 10}" y="${i * row + 19}" text-anchor="end">${esc(label(it))}</text>
          <rect x="${L}" y="${i * row + 7}" width="${w}" height="16" rx="2" fill="${color}"/>
          <text x="${L + w + 6}" y="${i * row + 19}">${fmt(value(it))}</text>`;
      })
      .join("")}
  </svg>`;
}

const FEATURE_LABELS = {
  carrier: "Compagnie", origin: "Aéroport de départ", dest: "Aéroport d'arrivée", month: "Mois", dow: "Jour de la semaine",
  dep_hour: "Heure de départ (heure)", arr_hour: "Heure d'arrivée", dep_min: "Heure de départ (minute)", distance: "Distance",
  crs_elapsed: "Durée prévue", origin_hour_deps: "Trafic au départ dans l'heure", dest_hour_arrs: "Trafic à l'arrivée dans l'heure",
  origin_day_deps: "Trafic du jour au départ", tail_leg: "Rang du vol dans la journée de l'avion", tail_legs_day: "Vols de l'avion dans la journée",
  holiday_days: "Proximité d'un jour férié",
};

const importanceChart = (rows) =>
  hbars(rows.slice(0, 10), (r) => FEATURE_LABELS[r.feature] || r.feature, (r) => r.gain_share, (v) => pct(v), "#16223a");
const causesChart = (rows) => hbars(rows, (r) => r.cause, (r) => r.share, (v) => pct(v), "#d9480f");

/* ---------- démarrage ---------- */

async function init() {
  setupTabs();
  setupSearch();
  setupWhatIf();
  try {
    META = await api("/api/meta");
  } catch (err) {
    $("main").insertAdjacentHTML("afterbegin", `<p class="error">Le serveur ne répond pas : ${esc(err.message)}</p>`);
    return;
  }
  const carriers = META.carriers.map((c) => `<option value="${esc(c.code)}">${esc(c.name)}</option>`).join("");
  $$("[data-carriers]").forEach((s) => s.insertAdjacentHTML("beforeend", carriers));
  const wf = $("#whatif");
  wf.carrier.value = META.carriers.find((c) => c.code === "UA") ? "UA" : META.carriers[0].code;
  $("#airports").innerHTML = META.airports.map((a) => `<option value="${esc(a.code)}">${esc(a.city)}</option>`).join("");

  const { min, max } = META.test_dates;
  const search = $("#search");
  Object.assign(search.date, { min, max, value: `${max.slice(0, 8)}15` });
  const soon = new Date(Date.now() + 21 * 864e5).toISOString().slice(0, 10);
  wf.date.value = soon;

  $$('[data-bind="testMonth"]').forEach((el) => (el.textContent = monthLabel(META.months.test)));
  const n = META.metrics.rows.train;
  const rowsText = n >= 1e6 ? `${nf(Math.round(n / 1e5) / 10)} million${n >= 2e6 ? "s" : ""} de` : nf(n);
  $$('[data-bind="rows"]').forEach((el) => (el.textContent = rowsText));
}

init();
