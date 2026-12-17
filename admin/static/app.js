/* Editorial control panel: read-only. */

const state = {
  summary: null,
  plan: [],
  waves: {},
  statuses: [],
  tasks: [],
  articles: [],
  events: [],
  slots: [],
  queue: [],
  errors: [],
  tab: "board",
};

const STAGE_LABEL = {
  NEW: "NEW", RESEARCH: "RESEARCH", EDITORIAL_APPROVAL: "EDITORIAL",
  WRITING: "WRITING", EDITING: "EDITING", FACT_CHECK: "FACT-CHECK",
  SEO_REVIEW: "SEO", FINAL_APPROVAL: "APPROVAL", PUBLISHING: "PUBLISH",
  QA_VERIFICATION: "QA", COMPLETED: "COMPLETED", FAILED: "FAILED",
  INTERRUPTED: "INTERRUPTED",
};

const esc = (s) => String(s ?? "");
const fmtTs = (sec) => sec ? new Date(sec * 1000).toLocaleString("ru-RU", {
  day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit",
}) : "—";

function el(tag, cls, text) {
  const n = document.createElement(tag);
  if (cls) n.className = cls;
  if (text !== undefined) n.textContent = text;
  return n;
}

function chip(text, cls) {
  const c = el("span", `chip ${cls || ""}`, text);
  return c;
}

async function getJSON(url) {
  const r = await fetch(url, { cache: "no-store" });
  if (!r.ok) throw new Error(`${url}: ${r.status}`);
  return r.json();
}

async function load() {
  const [summary, plan, statuses, tasks, articles, events] = await Promise.all([
    getJSON("/api/summary"),
    getJSON("/api/plan"),
    getJSON("/api/statuses"),
    getJSON("/api/tasks"),
    getJSON("/api/articles"),
    getJSON("/api/events?limit=60"),
  ]);
  state.summary = summary.summary;
  state.slots = summary.slots || [];
  state.queue = summary.queue || [];
  state.plan = plan.plan || [];
  state.waves = plan.waves || {};
  state.statuses = statuses.statuses || [];
  state.tasks = tasks.tasks || [];
  state.errors = tasks.errors || [];
  state.articles = articles.articles || [];
  state.events = events.events || [];
  renderAll();
}

function renderAll() {
  renderKpis();
  renderBoard();
  renderPlan();
  renderExtras();
  renderTech();
  renderServices();
  renderArticles();
  renderEvents();
  renderMeta();
}

function renderMeta() {
  const s = state.summary;
  const t = s ? fmtTs(s.generated_at) : "—";
  document.getElementById("updated").textContent = `обновлено ${t}`;
  document.getElementById("foot-updated").textContent = s ? `срез ${t}` : "";
  document.getElementById("state-errors").textContent = (state.errors || []).join("\n");
}

function renderKpis() {
  const s = state.summary;
  if (!s) return;
  const box = document.getElementById("kpis");
  box.replaceChildren();
  const items = [
    { num: s.plan_total, label: `план: ${s.plan_catalog} + ${s.plan_extras} идей + ${s.plan_tech} техн.`, cls: "" },
    { num: s.tasks_published, label: "опубликовано (state)", cls: "green" },
    { num: s.tasks_active, label: "в работе сейчас", cls: "blue" },
    { num: s.articles_files, label: "статей на диске", cls: "" },
    { num: s.statuses_total, label: "сервисов в матрице", cls: "" },
    { num: `${s.slots}/3`, label: `слотов · очередь ${s.queue}`, cls: "" },
  ];
  for (const it of items) {
    const k = el("div", `kpi ${it.cls}`);
    k.append(el("div", "num", String(it.num)), el("div", "label", it.label));
    box.append(k);
  }
}

function renderBoard() {
  const board = document.getElementById("board");
  board.replaceChildren();
  const stages = (state.summary?.stages || []);
  for (const stage of stages) {
    const tasks = state.tasks.filter((t) => t.stage === stage);
    const col = el("div", "col");
    const head = el("div", "col-head");
    head.append(el("span", "", STAGE_LABEL[stage] || stage), el("b", "", String(tasks.length)));
    const body = el("div", "col-body");
    for (const t of tasks) body.append(taskCard(t));
    col.append(head, body);
    board.append(col);
  }
  const slots = document.getElementById("slots");
  slots.replaceChildren();
  if (!state.slots.length) slots.append(el("div", "muted", "свободно"));
  for (const s of state.slots) {
    slots.append(el("div", "", `${s.agent} → ${s.task_id} · heartbeat ${fmtTs(s.heartbeat)}`));
  }
  const q = document.getElementById("queue");
  q.replaceChildren();
  if (!state.queue.length) q.append(el("div", "muted", "очередь пуста"));
  for (const x of state.queue) {
    q.append(el("div", "", `${x.agent} → ${x.task_id} · ${fmtTs(x.enqueued_at)}`));
  }
}

function taskCard(t) {
  const c = el("div", "task");
  c.append(el("div", "tid", `id ${t.id} · ${t.topic || ""}`));
  c.append(el("div", "ttl", t.title || "(без названия)"));
  const meta = el("div", "meta");
  meta.append(chip(`approval: ${t.approval || "pending"}`,
    t.approval === "approved" ? "green" : t.approval === "rejected" ? "red" : "yellow"));
  if (t.qa_status) meta.append(chip(`qa: ${t.qa_status}`, t.qa_status.includes("PASS") ? "green" : "gray"));
  if (t.error_count) meta.append(chip(`err ${t.error_count}`, "red"));
  if (t.publish_url) {
    const a = el("a", "", "в проде");
    a.href = t.publish_url; a.target = "_blank"; a.rel = "noopener";
    meta.append(a);
  }
  c.append(meta);
  return c;
}

function planRow(p) {
  const tr = el("tr");
  tr.append(el("td", "num", p.code));
  const tdTitle = el("td");
  tdTitle.append(el("div", "title", p.title));
  if (p.angle) tdTitle.append(el("div", "muted", p.angle));
  tr.append(tdTitle);
  tr.append(el("td", "q", p.query || ""));
  tr.append(el("td", "num", p.tier ? `T${p.tier}` : "—"));
  tr.append(el("td", "num", p.wave ? `в${p.wave}` : "—"));
  const td = el("td");
  td.append(statusChip(p.status));
  tr.append(td);
  const rel = el("td");
  const box = el("div", "rel");
  if (p.related?.length) {
    for (const r of p.related) {
      const c = chip(`${r.id}${r.exists ? "" : " · нет"}`, r.exists ? (r.built ? "green" : "gray") : "red");
      c.title = r.title || "";
      box.append(c);
    }
  } else box.append(el("span", "muted", "—"));
  rel.append(box);
  tr.append(rel);
  return tr;
}

function statusChip(status) {
  const map = {
    planned: ["запланировано", "gray"],
    in_progress: ["в работе", "blue"],
    ready: ["готово", "green"],
    blocked: ["блок", "red"],
  };
  const [label, cls] = map[status] || [status, "gray"];
  return chip(label, cls);
}

function renderPlan() {
  const search = document.getElementById("plan-search").value.toLowerCase().trim();
  const tier = document.getElementById("plan-tier").value;
  const status = document.getElementById("plan-status").value;
  const wave = document.getElementById("plan-wave").value;

  const waveSel = document.getElementById("plan-wave");
  if (waveSel.options.length <= 1) {
    for (const w of [1, 2, 3, 4, 5, 6, 7]) {
      const o = el("option", "", `Волна ${w}`); o.value = String(w); waveSel.append(o);
    }
  }

  const rows = state.plan.filter((p) => {
    if (tier && String(p.tier) !== tier) return false;
    if (status && p.status !== status) return false;
    if (wave && String(p.wave) !== wave) return false;
    if (p.kind === "tech") return false;
    if (search) {
      const hay = `${p.code} ${p.title} ${p.query} ${p.angle || ""}`.toLowerCase();
      if (!hay.includes(search)) return false;
    }
    return true;
  });
  const tbody = document.querySelector("#plan-table tbody");
  tbody.replaceChildren();
  for (const p of rows) tbody.append(planRow(p));
  const planOnly = state.plan.filter((p) => p.kind !== "tech").length;
  document.getElementById("plan-count").textContent = `${rows.length} из ${planOnly}`;
}

function renderExtras() {
  const search = document.getElementById("extra-search").value.toLowerCase().trim();
  const rows = state.plan.filter((p) => p.kind === "extra" && (
    !search || `${p.code} ${p.title} ${p.query} ${p.angle || ""}`.toLowerCase().includes(search)
  ));
  const tbody = document.querySelector("#extra-table tbody");
  tbody.replaceChildren();
  for (const p of rows) {
    const tr = el("tr");
    tr.append(el("td", "num", p.code));
    tr.append(el("td", "title", p.title));
    tr.append(el("td", "q", p.query || ""));
    tr.append(el("td", "muted", p.angle || ""));
    tr.append(el("td", "num", p.tier ? `T${p.tier}` : "—"));
    tbody.append(tr);
  }
  document.getElementById("extra-count").textContent = `${rows.length} тем`;
}

function renderTech() {
  const search = document.getElementById("tech-search").value.toLowerCase().trim();
  const tier = document.getElementById("tech-tier").value;
  const rows = state.plan.filter((p) => {
    if (p.kind !== "tech") return false;
    if (tier && String(p.tier) !== tier) return false;
    if (search && !`${p.code} ${p.title} ${p.query} ${p.angle || ""}`.toLowerCase().includes(search)) return false;
    return true;
  });
  const tbody = document.querySelector("#tech-table tbody");
  tbody.replaceChildren();
  for (const p of rows) {
    const tr = el("tr");
    tr.append(el("td", "num", p.code));
    tr.append(el("td", "title", p.title));
    tr.append(el("td", "q", p.query || ""));
    tr.append(el("td", "muted", p.angle || ""));
    tr.append(el("td", "num", p.tier ? `T${p.tier}` : "—"));
    tr.append(el("td", "num", p.wave ? `в${p.wave}` : "—"));
    tbody.append(tr);
  }
  document.getElementById("tech-count").textContent = `${rows.length} материалов`;
}

function renderServices() {
  const search = document.getElementById("service-search").value.toLowerCase().trim();
  const cat = document.getElementById("service-cat").value;
  const conf = document.getElementById("service-conf").value;
  const rows = state.statuses.filter((s) => {
    if (cat && !s.category.split("+").map((x) => x.trim()).includes(cat)) return false;
    if (conf && s.confidence !== conf) return false;
    if (search && !`${s.n} ${s.service} ${s.status} ${s.basis}`.toLowerCase().includes(search)) return false;
    return true;
  });
  const tbody = document.querySelector("#service-table tbody");
  tbody.replaceChildren();
  for (const s of rows) {
    const tr = el("tr");
    tr.append(el("td", "num", String(s.n)));
    tr.append(el("td", "title", s.service));
    tr.append(el("td", "", s.category));
    tr.append(el("td", "", s.status));
    const tdConf = el("td");
    const cls = s.confidence === "П" ? "green" : s.confidence === "С" ? "yellow"
      : s.confidence === "ПН" ? "orange" : "gray";
    tdConf.append(chip(s.confidence, cls));
    tr.append(tdConf);
    tr.append(el("td", "muted", s.basis));
    tbody.append(tr);
  }
  document.getElementById("service-count").textContent = `${rows.length} из ${state.statuses.length}`;
}

function renderArticles() {
  const search = document.getElementById("article-search").value.toLowerCase().trim();
  const filter = document.getElementById("article-filter").value;
  const taskById = Object.fromEntries(state.tasks.map((t) => [t.id, t]));
  const rows = state.articles.filter((a) => {
    const t = taskById[a.id];
    if (filter === "published" && !t?.publish_url) return false;
    if (filter === "built" && !a.built) return false;
    if (filter === "bespoke" && !a.bespoke) return false;
    if (search && !`${a.id} ${a.title} ${a.topic}`.toLowerCase().includes(search)) return false;
    return true;
  }).sort((x, y) => y.id.localeCompare(x.id));
  const tbody = document.querySelector("#article-table tbody");
  tbody.replaceChildren();
  for (const a of rows) {
    const t = taskById[a.id];
    const tr = el("tr");
    tr.append(el("td", "num", a.id));
    tr.append(el("td", "title", a.title));
    tr.append(el("td", "", a.topic));
    tr.append(el("td", "muted", a.updated || "—"));
    const tdBuilt = el("td");
    tdBuilt.append(chip(a.built ? "собрано" : "нет", a.built ? "green" : "gray"));
    tr.append(tdBuilt);
    const tdPub = el("td");
    if (t?.publish_url) {
      const link = el("a", "", "ссылка");
      link.href = t.publish_url; link.target = "_blank"; link.rel = "noopener";
      tdPub.append(chip("в проде", "green"), document.createTextNode(" "), link);
    } else {
      tdPub.append(chip("не публиковалась", "gray"));
    }
    tr.append(tdPub);
    tbody.append(tr);
  }
  document.getElementById("article-count").textContent = `${rows.length} из ${state.articles.length}`;
}

function renderEvents() {
  const tbody = document.querySelector("#event-table tbody");
  tbody.replaceChildren();
  for (const e of state.events) {
    const tr = el("tr");
    tr.append(el("td", "muted", fmtTs(e.ts)));
    tr.append(el("td", "num", e.task_id || "—"));
    tr.append(el("td", "", e.event));
    tr.append(el("td", "muted", e.detail || ""));
    tbody.append(tr);
  }
}

function bind() {
  document.querySelectorAll(".tab").forEach((b) => {
    b.addEventListener("click", () => {
      state.tab = b.dataset.tab;
      document.querySelectorAll(".tab").forEach((x) => x.classList.toggle("active", x === b));
      document.querySelectorAll(".tab-panel").forEach((p) => p.classList.add("hidden"));
      document.getElementById(`tab-${state.tab}`).classList.remove("hidden");
    });
  });
  const rerenderPlan = () => renderPlan();
  const rerenderExtras = () => renderExtras();
  const rerenderTech = () => renderTech();
  const rerenderServices = () => renderServices();
  const rerenderArticles = () => renderArticles();
  document.getElementById("plan-search").addEventListener("input", rerenderPlan);
  document.getElementById("plan-tier").addEventListener("change", rerenderPlan);
  document.getElementById("plan-status").addEventListener("change", rerenderPlan);
  document.getElementById("plan-wave").addEventListener("change", rerenderPlan);
  document.getElementById("extra-search").addEventListener("input", rerenderExtras);
  document.getElementById("tech-search").addEventListener("input", rerenderTech);
  document.getElementById("tech-tier").addEventListener("change", rerenderTech);
  document.getElementById("service-search").addEventListener("input", rerenderServices);
  document.getElementById("service-cat").addEventListener("change", rerenderServices);
  document.getElementById("service-conf").addEventListener("change", rerenderServices);
  document.getElementById("article-search").addEventListener("input", rerenderArticles);
  document.getElementById("article-filter").addEventListener("change", rerenderArticles);
  document.getElementById("refresh").addEventListener("click", () => load().catch(showError));
  setInterval(() => { if (!document.hidden) load().catch(showError); }, 15000);
}

function showError(err) {
  const box = document.getElementById("state-errors");
  if (box) box.textContent = String(err);
}

bind();
load().catch(showError);
