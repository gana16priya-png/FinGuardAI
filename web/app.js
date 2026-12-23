"use strict";
const $ = (id) => document.getElementById(id);
const el = (tag, text, cls) => {
  const n = document.createElement(tag);
  if (text !== undefined) n.textContent = text;
  if (cls) n.className = cls;
  return n;
};
const pct = (x) => `${(x * 100).toFixed(1)}%`;
const num = (x) => Number(x).toLocaleString("en-US");
const usd = (x) =>
  Number(x).toLocaleString("en-US", { style: "currency", currency: "USD" });
let cases = [],
  selected = 0,
  current = null,
  results = null,
  metrics = null,
  filter = "all",
  running = false;
let graphState = null,
  graphSelection = null,
  graphHover = null,
  graphPositions = [],
  toastTimer,
  evalModel = null,
  capacityMode = "validation_f2";
const fields = [
  ["customer_id", "Customer ID", "text"],
  ["merchant_id", "Merchant ID", "text"],
  ["device_id", "Device ID", "text"],
  ["amount", "Amount (USD)", "number", 0.01, 10000, 0.01],
  ["account_age_days", "Account age (days)", "number", 1, 10000, 1],
  ["attempts_1h", "Attempts / hour", "number", 0, 100, 1],
  ["new_device", "New device (0/1)", "number", 0, 1, 1],
  ["cross_border", "Cross-border (0/1)", "number", 0, 1, 1],
  ["merchant_dispute_rate", "Dispute rate", "number", 0, 1, 0.0001],
  ["hour", "Hour (0–23)", "number", 0, 23, 1],
];
const makeScenario = () => ({
  tx_id: "SIM-SHARED",
  customer_id: "C-101",
  merchant_id: "M-18",
  device_id: "D-701",
  amount: 950,
  account_age_days: 19,
  attempts_1h: 8,
  new_device: 1,
  cross_border: 1,
  merchant_dispute_rate: 0.12,
  hour: 2,
});
for (const [key, label, type, min, max, step] of fields) {
  const wrap = el("div", undefined, "field"),
    caption = el("label", label),
    input = el("input");
  caption.htmlFor = key;
  input.id = key;
  input.type = type;
  input.required = true;
  if (type === "number") {
    input.min = min;
    input.max = max;
    input.step = step;
  } else {
    input.maxLength = 5;
    input.pattern =
      key === "merchant_id"
        ? "M-[0-9]{2}"
        : key === "customer_id"
          ? "C-[0-9]{3}"
          : "D-[0-9]{3}";
  }
  wrap.append(caption, input);
  $("fields").append(wrap);
}
async function api(url, options) {
  const r = await fetch(url, options);
  if (!r.ok)
    throw new Error(
      `Request failed (${r.status}). Check input ranges and try again.`,
    );
  return r.json();
}
function toast(text) {
  $("toast").textContent = text;
  $("toast").classList.add("show");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => $("toast").classList.remove("show"), 2500);
}
function status(state, label) {
  $("systemStatus").className = "system-status " + state;
  $("systemStatus").replaceChildren(el("i"), document.createTextNode(label));
}
function caseTag(c, i) {
  return i === 0
    ? "Constructed demo"
    : c.cross_border
      ? "Cross-border"
      : c.amount >= 500
        ? "High value"
        : "Held-out case";
}
function renderCases() {
  const q = $("caseSearch").value.trim().toLowerCase();
  const matching = cases
    .map((c, i) => ({ c, i }))
    .filter(({ c, i }) => {
      if (filter === "cross" && !c.cross_border) return false;
      if (filter === "high" && c.amount < 500) return false;
      return (
        !q ||
        `${c.tx_id} ${c.customer_id} ${c.device_id} ${c.merchant_id} ${caseTag(c, i)}`
          .toLowerCase()
          .includes(q)
      );
    });
  $("caseCount").textContent = `${matching.length}/${cases.length}`;
  const list = $("caseList");
  list.replaceChildren();
  for (const { c, i } of matching) {
    const b = el(
      "button",
      undefined,
      "case-row" + (i === selected ? " selected" : ""),
    );
    b.type = "button";
    b.dataset.case = String(i);
    b.setAttribute("aria-pressed", String(i === selected));
    b.disabled = running;
    const top = el("div", undefined, "case-top");
    top.append(el("strong", c.tx_id), el("span", usd(c.amount), "amount"));
    const bottom = el("div", undefined, "case-bottom");
    bottom.append(
      el("span", `${c.customer_id} · ${c.device_id}`),
      el("span", caseTag(c, i), "case-tag" + (i === 0 ? " demo" : "")),
    );
    b.append(top, bottom);
    b.addEventListener("click", () => selectCase(i, true));
    list.append(b);
  }
  if (!matching.length)
    list.append(el("p", "No matching cases.", "empty-list"));
}
$("caseSearch").addEventListener("input", renderCases);
for (const b of document.querySelectorAll("[data-filter]"))
  b.addEventListener("click", () => {
    filter = b.dataset.filter;
    for (const x of document.querySelectorAll("[data-filter]")) {
      const active = x === b;
      x.classList.toggle("active", active);
      x.setAttribute("aria-pressed", String(active));
    }
    renderCases();
  });
async function selectCase(i, run) {
  if (running) return;
  selected = i;
  current = cases[i];
  for (const [key] of fields) $(key).value = current[key];
  renderCases();
  if (run) await analyze();
}
function readForm() {
  const tx = { tx_id: current.tx_id };
  for (const [key, , type] of fields)
    tx[key] = type === "number" ? Number($(key).value) : $(key).value;
  if (fields.some(([k]) => tx[k] !== current[k])) tx.tx_id = "SIM-CUSTOM";
  return tx;
}
$("caseForm").addEventListener("submit", (e) => {
  e.preventDefault();
  if (current) analyze(readForm());
});
async function analyze(transaction) {
  if (running || !current) return;
  running = true;
  $("formError").textContent = "";
  $("analyze").disabled = true;
  $("analyze").textContent = "Investigating…";
  $("download").disabled = true;
  $("assessment").setAttribute("aria-busy", "true");
  document.querySelector(".case-workspace").classList.add("loading");
  renderCases();
  try {
    const tx = transaction || current;
    const response = await api("/api/analyze", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(tx),
    });
    results = response;
    renderResult(response);
    status("ready", "Sandbox online");
  } catch (e) {
    $("formError").textContent = e.message;
    $("caseEditor").open = true;
    toast(e.message);
  } finally {
    running = false;
    $("assessment").removeAttribute("aria-busy");
    document.querySelector(".case-workspace").classList.remove("loading");
    $("analyze").disabled = false;
    $("analyze").replaceChildren(
      document.createTextNode("Run investigation "),
      el("span", "→"),
    );
    $("download").disabled = !results;
    renderCases();
  }
}
function renderResult(r) {
  const risk = r.risk,
    flagged = risk.review;
  $("caseId").textContent =
    `${r.tx.tx_id} · ${usd(r.tx.amount)} · ${risk.model}`;
  const mode = $("mode");
  mode.className =
    "mode" + (r.report.mode === "llm-verified-evidence" ? " verified" : "");
  mode.textContent =
    r.report.mode === "llm-verified-evidence"
      ? "Verified LLM evidence"
      : r.report.fallback
        ? "Offline fallback"
        : "Offline evidence";
  const area = $("assessment");
  area.className = "risk-grid";
  area.replaceChildren();
  const left = el("div", undefined, "score-block"),
    score = el("div", undefined, "score-line");
  score.append(
    el("strong", pct(risk.score), flagged ? "flagged" : ""),
    el(
      "span",
      flagged ? "Review flag" : "Below threshold",
      "risk-badge" + (flagged ? " flagged" : ""),
    ),
  );
  const track = el("div", undefined, "risk-track"),
    fill = el("div", undefined, "score-fill" + (flagged ? " flagged" : "")),
    marker = el("span", undefined, "threshold-marker");
  track.setAttribute("role", "img");
  track.setAttribute(
    "aria-label",
    `Model score ${pct(risk.score)}, threshold ${pct(risk.threshold)}`,
  );
  marker.style.left = pct(risk.threshold);
  marker.title = `Review threshold: ${pct(risk.threshold)}`;
  track.append(fill, marker);
  const scale = el("div", undefined, "scale");
  scale.append(el("span", "0%"), el("span", "100%"));
  left.append(
    el("div", "Model score (uncalibrated)", "score-label"),
    score,
    track,
    scale,
  );
  requestAnimationFrame(() => {
    fill.style.width = pct(risk.score);
  });
  const right = el("div", undefined, "risk-summary");
  right.append(
    el("h3", flagged ? "Human review suggested" : "Below review threshold"),
    el("p", "The model score is an indicator, not a finding of fraud."),
    el("p", `F2 threshold · ${pct(risk.threshold)}`, "threshold-text"),
  );
  area.append(left, right);
  const sh = el("div", undefined, "signal-header");
  sh.append(
    el("strong", "Observed signals"),
    el("small", `${risk.signals.length} contextual flags`),
  );
  const tags = el("div", undefined, "signal-list");
  for (const s of risk.signals) tags.append(el("span", s.label, "signal"));
  if (!risk.signals.length)
    tags.append(el("span", "No configured flags", "fine"));
  $("signals").replaceChildren(sh, tags);
  const note = el("div", undefined, "advisory");
  note.append(
    el("strong", "Analyst note"),
    el("p", r.report.summary),
    el("p", `References: ${r.report.citations.join(", ") || "none"}`, "fine"),
  );
  if (r.report.mode === "llm-verified-evidence")
    note.append(
      el(
        "p",
        "Structured LLM evidence was checked; generated prose is not shown.",
        "fine",
      ),
    );
  $("advice").replaceChildren(note);
  $("evidenceCount").textContent = String(r.policies.length);
  $("policies").replaceChildren();
  r.policies.forEach((p, i) => {
    const details = el("details", undefined, "policy"),
      summary = el("summary"),
      title = el("div", undefined, "policy-title");
    title.append(el("code", p.id), el("span", p.title));
    const similarity = el("span", p.similarity.toFixed(2), "policy-score");
    similarity.title = "Vector similarity (not confidence)";
    summary.append(title, similarity);
    details.append(summary, el("p", p.text));
    details.open = i === 0;
    $("policies").append(details);
  });
  if (!r.policies.length)
    $("policies").append(el("p", "No policy matches.", "fine"));
  graphState = { graph: r.graph, tx: r.tx };
  graphSelection = null;
  graphHover = null;
  $("graphNote").textContent =
    `${r.graph.shared_accounts} other historical accounts linked to this device. Showing up to 8; links do not establish fraud.`;
  $("edgeList").replaceChildren(
    ...r.graph.edges.map((e) =>
      el(
        "p",
        `${e.source} ↔ ${e.target} · ${e.current ? "current transaction only" : `${e.count} historical events`}`,
      ),
    ),
  );
  inspectNode(null);
  drawGraph();
  $("totalTime").textContent = r.latency_ms.toFixed(1) + " ms";
  const max = Math.max(...r.trace.map((t) => t.ms), 0.001);
  $("trace").replaceChildren(
    ...r.trace.map((t) => {
      const stage = el(
          "div",
          undefined,
          "stage" + (t.status === "ok" ? "" : " fallback"),
        ),
        meter = el("div", undefined, "duration-track"),
        fill = el("span");
      fill.style.width = pct(t.ms / max);
      meter.append(fill);
      stage.append(
        el("div", t.status === "ok" ? "Complete" : t.status, "stage-status"),
        el("strong", t.stage),
        el("small", t.ms.toFixed(2) + " ms"),
        meter,
      );
      return stage;
    }),
  );
}
function inspectNode(id) {
  if (!graphState) return;
  const g = graphState.graph,
    node = g.nodes.find((n) => n.id === id);
  if (!node) {
    $("nodeInspector").textContent =
      "Select a customer, device or merchant to inspect its visible links.";
    return;
  }
  const edges = g.edges.filter((e) => e.source === id || e.target === id);
  const count = edges.filter((e) => !e.current).length;
  $("nodeInspector").textContent =
    `${node.id} · ${node.kind} · ${edges.length} visible link${edges.length === 1 ? "" : "s"} (${count} historical).`;
}
function drawGraph() {
  if (!graphState) return;
  const { graph: g, tx } = graphState,
    c = $("graph"),
    w = c.clientWidth,
    h = c.clientHeight;
  if (!w || !h) return;
  const dpr = Math.min(window.devicePixelRatio || 1, 2);
  c.width = w * dpr;
  c.height = h * dpr;
  const ctx = c.getContext("2d");
  ctx.scale(dpr, dpr);
  ctx.clearRect(0, 0, w, h);
  const pos = new Map();
  const others = g.nodes.filter(
    (n) => ![tx.customer_id, tx.device_id, tx.merchant_id].includes(n.id),
  );
  pos.set(tx.customer_id, [w * 0.17, h * 0.47]);
  pos.set(tx.device_id, [w * 0.44, h * 0.26]);
  pos.set(tx.merchant_id, [w * 0.42, h * 0.74]);
  others.forEach((n, i) => {
    const rows = Math.ceil(others.length / 2);
    const col = i % 2,
      row = Math.floor(i / 2);
    pos.set(n.id, [
      w * (col ? 0.86 : 0.69),
      h * (0.13 + (row + 0.15) * (0.7 / Math.max(1, rows - 1))),
    ]);
  });
  const active = graphSelection || graphHover;
  const linked = new Set([active]);
  for (const e of g.edges) {
    if (e.source === active) linked.add(e.target);
    if (e.target === active) linked.add(e.source);
  }
  for (const e of g.edges) {
    const a = pos.get(e.source),
      b = pos.get(e.target);
    if (!a || !b) continue;
    const emphasized = active && (e.source === active || e.target === active);
    ctx.beginPath();
    ctx.setLineDash(e.current ? [4, 4] : []);
    ctx.globalAlpha = active && !emphasized ? 0.21 : 1;
    ctx.strokeStyle = emphasized
      ? "#39744f"
      : e.current
        ? "#bc965e"
        : "#b1c2b5";
    ctx.lineWidth = emphasized ? 2.1 : Math.min(2.2, 1 + e.count / 12);
    ctx.moveTo(...a);
    ctx.lineTo(...b);
    ctx.stroke();
  }
  ctx.setLineDash([]);
  graphPositions = [];
  for (const n of g.nodes) {
    const p = pos.get(n.id);
    if (!p) continue;
    const main = n.id === tx.customer_id,
      radius = main ? 14 : 10,
      highlighted = n.id === active;
    const color = {
      customer: "#537ba3",
      device: "#2e815c",
      merchant: "#b68a49",
    }[n.kind];
    ctx.globalAlpha = active && !linked.has(n.id) ? 0.45 : 1;
    if (highlighted || main) {
      ctx.beginPath();
      ctx.arc(...p, radius + 5, 0, Math.PI * 2);
      ctx.strokeStyle = color;
      ctx.globalAlpha = 0.28;
      ctx.lineWidth = 2;
      ctx.stroke();
      ctx.globalAlpha = 1;
    }
    ctx.beginPath();
    ctx.arc(...p, radius, 0, Math.PI * 2);
    ctx.fillStyle = color;
    ctx.fill();
    ctx.font = `${main || highlighted ? "bold " : ""}10px Segoe UI, Arial`;
    ctx.textAlign = "center";
    ctx.fillStyle = "#354f41";
    ctx.fillText(n.id, p[0], p[1] + radius + 12);
    graphPositions.push({ id: n.id, x: p[0], y: p[1], radius: radius + 8 });
  }
  ctx.globalAlpha = 1;
}
function hit(e) {
  const rect = $("graph").getBoundingClientRect(),
    x = e.clientX - rect.left,
    y = e.clientY - rect.top;
  return (
    graphPositions.find((n) => Math.hypot(x - n.x, y - n.y) <= n.radius)?.id ||
    null
  );
}
$("graph").addEventListener("pointermove", (e) => {
  const id = hit(e);
  if (id !== graphHover) {
    graphHover = id;
    drawGraph();
  }
});
$("graph").addEventListener("pointerleave", () => {
  graphHover = null;
  drawGraph();
});
$("graph").addEventListener("click", (e) => {
  graphSelection = hit(e);
  inspectNode(graphSelection);
  drawGraph();
});
$("graph").addEventListener("keydown", (e) => {
  if (!graphState) return;
  if (e.key === "ArrowRight" || e.key === "ArrowLeft") {
    e.preventDefault();
    const ids = graphState.graph.nodes.map((n) => n.id),
      i = ids.indexOf(graphSelection);
    graphSelection =
      ids[(i + (e.key === "ArrowRight" ? 1 : -1) + ids.length) % ids.length];
    inspectNode(graphSelection);
    drawGraph();
  } else if (e.key === "Escape") {
    graphSelection = null;
    inspectNode(null);
    drawGraph();
  }
});
$("resetGraph").addEventListener("click", () => {
  graphSelection = null;
  graphHover = null;
  inspectNode(null);
  drawGraph();
});
if (window.ResizeObserver)
  new ResizeObserver(() => drawGraph()).observe($("graph"));
else window.addEventListener("resize", drawGraph);
$("download").addEventListener("click", () => {
  if (!results) return;
  const blob = new Blob([JSON.stringify(results, null, 2)], {
      type: "application/json",
    }),
    url = URL.createObjectURL(blob),
    a = el("a");
  a.href = url;
  a.download = `finguard-${results.tx.tx_id}.json`;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
  toast("Investigation exported as JSON");
});
function panel(title, subtitle) {
  const p = el("section", undefined, "panel"),
    head = el("div", undefined, "panel-head"),
    wrap = el("div");
  wrap.append(el("h2", title), el("p", subtitle));
  head.append(wrap);
  p.append(head);
  return p;
}
function metric(label, value, detail, cls = "") {
  const d = el("div", undefined, "metric " + cls);
  d.append(el("span", label), el("strong", value), el("small", detail));
  return d;
}
function numericBlock(label, value) {
  const d = el("div");
  d.append(el("span", label), el("strong", value));
  return d;
}
function bar(label, value, max, cls, click) {
  const b = el("button", undefined, "bar-row " + cls);
  b.type = "button";
  const labelRow = el("div", undefined, "bar-label");
  labelRow.append(el("span", label), el("span", value.toFixed(3)));
  const track = el("div", undefined, "bar-track"),
    fill = el("span", undefined, "bar-fill");
  fill.style.width = pct(value / max);
  track.append(fill);
  b.append(labelRow, track);
  if (click) {
    b.addEventListener("click", click);
    b.setAttribute("aria-pressed", String(cls.includes("selected")));
  } else b.disabled = true;
  return b;
}
function evaluation() {
  if (!metrics) return;
  const m = metrics.model,
    w = metrics.workflow,
    l = metrics.live_llm,
    c = metrics.review_capacity;
  const selected = m.selected_model;
  const active = evalModel || selected;
  const score = m.models[active],
    target = $("evalContent");
  target.replaceChildren();
  const strip = el("div", undefined, "metrics-strip eval-stats");
  strip.append(
    metric("Dataset", num(m.dataset.total), "Synthetic transactions"),
    metric(
      "Train / validation",
      `${num(m.dataset.train)} / ${num(m.dataset.validation)}`,
      "Chronological",
    ),
    metric(
      "Holdout",
      num(m.dataset.test),
      `${m.dataset.test_fraud_count} positive labels`,
    ),
    metric(
      "Fraud prevalence",
      pct(m.dataset.test_prevalence),
      "No-skill average precision",
    ),
  );
  target.append(strip);
  const grid = el("div", undefined, "eval-grid");
  const compare = panel(
      "Model comparison",
      "Holdout average precision · select a model",
    ),
    bars = el("div", undefined, "bar-list"),
    max = Math.max(0.3, ...Object.values(m.models).map((x) => x.pr_auc)) * 1.1;
  bars.append(
    bar("No-skill baseline", m.dataset.test_prevalence, max, "baseline"),
  );
  for (const [name, value] of Object.entries(m.models))
    bars.append(
      bar(
        name + (name === selected ? " · selected on validation" : ""),
        value.pr_auc,
        max,
        (name === active ? "selected " : "") +
          (name.startsWith("Ablation") ? "ablation" : ""),
        () => {
          evalModel = name;
          evaluation();
        },
      ),
    );
  compare.append(
    bars,
    el(
      "p",
      "Model selection used validation average precision, not the held-out set.",
      "bar-help",
    ),
  );
  const matrixPanel = panel(
      "Review threshold outcomes",
      `${active} · validation F2 threshold ${pct(score.threshold)}`,
    ),
    matrix = el("div", undefined, "matrix");
  for (const [label, key] of [
    ["True negatives", "tn"],
    ["False positives", "fp"],
    ["False negatives", "fn"],
    ["True positives", "tp"],
  ]) {
    const d = el("div", undefined, key === "fp" || key === "fn" ? "error" : "");
    d.append(el("small", label), el("strong", num(score.confusion[key])));
    matrix.append(d);
  }
  matrixPanel.append(
    matrix,
    el(
      "p",
      `Precision ${pct(score.precision)} · Recall ${pct(score.recall)} · ROC-AUC ${score.roc_auc.toFixed(3)}`,
      "fine",
    ),
  );
  grid.append(compare, matrixPanel);
  const tablePanel = panel(
      "Model metrics",
      "Comparisons at thresholds chosen on validation data",
    ),
    wrap = el("div", undefined, "table-wrap"),
    table = el("table", undefined, "metric-table"),
    header = el("tr");
  for (const h of ["Model", "PR-AUC", "ROC-AUC", "Precision", "Recall", "F1"])
    header.append(el("th", h));
  const thead = el("thead");
  thead.append(header);
  const tbody = el("tbody");
  for (const [name, x] of Object.entries(m.models)) {
    const tr = el("tr", undefined, name === selected ? "chosen" : "");
    for (const v of [
      name,
      x.pr_auc.toFixed(3),
      x.roc_auc.toFixed(3),
      pct(x.precision),
      pct(x.recall),
      x.f1.toFixed(3),
    ])
      tr.append(el("td", v));
    tbody.append(tr);
  }
  table.append(thead, tbody);
  wrap.append(table);
  tablePanel.append(wrap);
  tablePanel.classList.add("full-span");
  grid.append(tablePanel);
  if (c) {
    const capacity = panel(
        "Review capacity",
        "Selected logistic regression · held-out sample",
      ),
      ctl = el("div", undefined, "capacity-control");
    const stats = el("div", undefined, "capacity-stats"),
      explain = el("p", undefined, "small-note");
    function update() {
      const x = c[capacityMode];
      stats.replaceChildren(
        numericBlock("Alerts", `${num(x.alerts)} (${pct(x.alert_rate)})`),
        numericBlock("Precision", pct(x.precision)),
        numericBlock("Recall", pct(x.recall)),
      );
      explain.textContent =
        capacityMode === "validation_f2"
          ? `${num(x.fp)} false positives among ${num(x.alerts)} alerts. High recall comes with heavy human-review workload.`
          : `${num(x.tp)} true positives, ${num(x.fp)} false positives; rank by predicted risk without test-label tuning. A fixed review budget, not a production threshold.`;
      for (const b of ctl.children) {
        const on = b.dataset.cap === capacityMode;
        b.classList.toggle("active", on);
        b.setAttribute("aria-pressed", String(on));
      }
    }
    for (const [id, label] of [
      ["validation_f2", "F2 threshold"],
      ["top_5_percent", "Top 5% alerts"],
    ]) {
      const b = el("button", label);
      b.dataset.cap = id;
      b.type = "button";
      b.addEventListener("click", () => {
        capacityMode = id;
        update();
      });
      ctl.append(b);
    }
    capacity.append(ctl, stats, explain);
    update();
    grid.append(capacity);
  }
  const offline = panel(
    "Offline evaluation",
    "Retrieval and workflow contract checks",
  );
  if (w) {
    const bl = el("div", undefined, "benchmark-list");
    for (const [name, value] of [
      [
        "Retrieval hits (top 3)",
        `${Math.round(w.retrieval.hit_at_3 * w.retrieval.queries)}/${w.retrieval.queries}`,
      ],
      ["Completed cases", `${w.workflow.completed}/${w.workflow.cases}`],
      [
        "Citation membership",
        `${w.workflow.valid_citations}/${w.workflow.cases}`,
      ],
      [
        "p50 / p95 latency",
        `${w.workflow.p50_ms.toFixed(1)} / ${w.workflow.p95_ms.toFixed(1)} ms`,
      ],
    ]) {
      const row = el("div");
      row.append(el("span", name), el("strong", value));
      bl.append(row);
    }
    offline.append(
      bl,
      el(
        "p",
        "Small hand-authored query set; citation membership is not factuality. Offline timings exclude live model inference.",
        "fine",
      ),
    );
  } else
    offline.append(
      el(
        "p",
        "Run python -m finguard.evaluate to generate offline metrics.",
        "fine",
      ),
    );
  grid.append(offline);
  if (l) {
    const pilot = panel(
        "Local LLM pilot",
        `${l.model} · ${l.cases} fixed holdout cases`,
      ),
      stats = el("div", undefined, "pilot-grid");
    stats.append(
      numericBlock(
        "Structured contract passes",
        `${l.strict_advisory_success}/${l.cases}`,
      ),
      numericBlock(
        "Exact fields matched",
        `${l.evidence_fields_correct}/${l.evidence_fields_total}`,
      ),
      numericBlock("Median local latency", `${(l.p50_ms / 1000).toFixed(2)} s`),
      numericBlock(
        "Input / output tokens",
        `${num(l.prompt_tokens)} / ${num(l.completion_tokens)}`,
      ),
    );
    pilot.classList.add("full-span");
    pilot.append(
      stats,
      el(
        "p",
        "Four-case pilot only. Validated structured fields do not establish free-text factuality. No external API fees; local hardware and electricity excluded.",
        "small-note",
      ),
    );
    grid.append(pilot);
  }
  target.append(grid);
}
function navigate(view) {
  const isEval = view === "evaluate";
  $("investigate").classList.toggle("hidden", isEval);
  $("evaluate").classList.toggle("hidden", !isEval);
  $("breadcrumb").textContent = isEval ? "Model performance" : "Investigations";
  for (const b of document.querySelectorAll(".nav[data-view]")) {
    const active = b.dataset.view === view;
    b.classList.toggle("active", active);
    if (active) b.setAttribute("aria-current", "page");
    else b.removeAttribute("aria-current");
  }
  $("download").classList.toggle("hidden", isEval);
  if (isEval) evaluation();
  else requestAnimationFrame(drawGraph);
  window.scrollTo(0, 0);
}
for (const control of document.querySelectorAll("[data-view]"))
  control.addEventListener("click", () => navigate(control.dataset.view));
(async () => {
  try {
    const [records, data] = await Promise.all([
      api("/api/cases"),
      api("/api/metrics"),
    ]);
    cases = [makeScenario(), ...records];
    metrics = data;
    const m = data.model,
      s = m.models[m.selected_model];
    $("datasetSize").textContent = num(m.dataset.test);
    $("fraudRate").textContent =
      `${m.dataset.test_fraud_count} fraud labels · ${pct(m.dataset.test_prevalence)}`;
    $("prAuc").textContent = s.pr_auc.toFixed(3);
    $("baseline").textContent =
      `Baseline ${m.dataset.test_prevalence.toFixed(3)}`;
    $("recall").textContent = pct(s.recall);
    $("precision").textContent = pct(s.precision);
    $("alertVolume").textContent =
      `${num(s.confusion.tp + s.confusion.fp)} / ${num(m.dataset.test)} flagged`;
    status("ready", "Sandbox online");
    await selectCase(0, true);
  } catch (e) {
    status("error", "Connection unavailable");
    $("assessment").textContent =
      "Unable to load the demo. Verify the local API is running and reload.";
    $("formError").textContent = e.message;
  }
})();
