/* MindfulScroll - frontend logic (plain JavaScript, no libraries) */
(function () {
  "use strict";

  // ---------- Settings ----------
  // If the site is opened from the backend itself (http://127.0.0.1:8000/app/) use the same origin.
  // Otherwise (Live Server, port 5500) talk to the backend on port 8000.
  const API_BASE = window.MINDFUL_API_BASE !== undefined
    ? window.MINDFUL_API_BASE
    : (location.port === "8000" ? "" : "http://127.0.0.1:8000");

  const FIELDS = ["total_usage_minutes", "sessions", "avg_session_minutes", "late_night_minutes", "study_time_minutes", "usage_spikes"];
  // Same limits as backend/limits.py
  const LIMITS = {
    total_usage_minutes: { max: 1440, integer: false, label: "Total usage" },
    sessions: { max: 500, integer: true, label: "Sessions" },
    avg_session_minutes: { max: 1440, integer: false, label: "Average session" },
    late_night_minutes: { max: 720, integer: false, label: "Late-night usage" },
    study_time_minutes: { max: 1440, integer: false, label: "Study time" },
    usage_spikes: { max: 100, integer: true, label: "Usage spikes" },
  };
  const CAT = {
    "Low Concern": { cls: "low", color: "#1f8a70", chip: "cat-low" },
    "Moderate Concern": { cls: "mod", color: "#d99a1c", chip: "cat-mod" },
    "Needs Attention": { cls: "att", color: "#d9506c", chip: "cat-att" },
  };
  const CATS = Object.keys(CAT);

  // ---------- Small helpers ----------
  const $ = (id) => document.getElementById(id);
  function el(tag, attrs, ...kids) {
    const node = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs || {})) {
      if (k === "class") node.className = v;
      else if (k === "style") node.style.cssText = v;
      else node.setAttribute(k, v);
    }
    for (const kid of kids.flat()) {
      if (kid === null || kid === undefined || kid === false) continue;
      node.append(kid.nodeType ? kid : document.createTextNode(String(kid)));
    }
    return node; // text is always inserted as text, so user data can't inject HTML
  }
  const fmtNum = (n) => (Math.round(n * 10) / 10).toLocaleString();
  const fmtDate = (iso) => new Date(iso).toLocaleString([], { dateStyle: "medium", timeStyle: "short" });
  const fmtDay = (iso) => new Date(iso + "T00:00:00").toLocaleDateString([], { month: "short", day: "numeric" });
  const pct = (p) => Math.round(p * 100) + "%";

  class ApiError extends Error {
    constructor(message, status, code, details) { super(message); this.status = status; this.code = code; this.details = details || []; }
  }

  async function api(path, options) {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 15000);
    let res;
    try {
      res = await fetch(API_BASE + path, { ...options, signal: controller.signal });
    } catch (err) {
      const msg = err.name === "AbortError"
        ? "The backend took too long to respond. Please try again."
        : "Can't reach the MindfulScroll backend. Make sure it is running (uvicorn backend.main:app --reload) and try again.";
      throw new ApiError(msg, 0, "NETWORK_ERROR");
    } finally { clearTimeout(timer); }

    let body = null;
    try { body = await res.json(); } catch (_) { /* not JSON */ }
    if (!res.ok || !body || body.success !== true) {
      const e = body && body.error;
      throw new ApiError(e ? e.message : `The backend returned an unexpected response (status ${res.status}).`, res.status, e && e.code, e && e.details);
    }
    return body.data;
  }

  // ---------- Shared: nav + backend status ----------
  const toggle = $("nav-toggle");
  if (toggle) toggle.addEventListener("click", () => {
    const open = $("nav-links").classList.toggle("open");
    toggle.setAttribute("aria-expanded", String(open));
  });

  async function checkHealth() {
    const pill = $("api-status");
    if (!pill) return;
    try {
      const h = await api("/health");
      const ready = h.model_loaded && h.storage_writable;
      pill.className = "status " + (ready ? "online" : "offline");
      pill.textContent = ready ? "Backend online, model ready" : (!h.model_loaded ? "Backend online, model missing" : "Backend online, storage problem");
    } catch (_) {
      pill.className = "status offline";
      pill.textContent = "Backend offline";
    }
  }

  // ---------- Usage page ----------
  function initUsagePage() {
    const form = $("usage-form");
    const button = $("analyze-btn");
    const banner = $("form-banner");
    let isSubmitting = false;

    function setFieldError(name, message) {
      const wrap = form.querySelector(`[data-field="${name}"]`);
      const input = $(name);
      wrap.classList.toggle("invalid", !!message);
      input.setAttribute("aria-invalid", message ? "true" : "false");
      $(name + "-error").textContent = message || "";
    }
    function clearErrors() { FIELDS.forEach((f) => setFieldError(f, "")); banner.classList.add("hidden"); }
    function showBanner(msg) { banner.textContent = msg; banner.classList.remove("hidden"); }

    function validate() {
      const errors = {}; const values = {};
      for (const name of FIELDS) {
        const raw = $(name).value.trim();
        const rule = LIMITS[name];
        if (raw === "") { errors[name] = "Please enter a number (use 0 if none)."; continue; }
        const n = Number(raw);
        if (!Number.isFinite(n)) errors[name] = "Please enter a valid number.";
        else if (n < 0) errors[name] = "Must be 0 or more.";
        else if (n > rule.max) errors[name] = `Must be ${rule.max} or less.`;
        else if (rule.integer && !Number.isInteger(n)) errors[name] = "Please enter a whole number.";
        else values[name] = n;
      }
      const v = values;
      if (!errors.late_night_minutes && !errors.total_usage_minutes && v.late_night_minutes > v.total_usage_minutes)
        errors.late_night_minutes = "Late-night usage can't be more than your total usage.";
      if (!errors.avg_session_minutes && !errors.total_usage_minutes && v.avg_session_minutes > v.total_usage_minutes)
        errors.avg_session_minutes = "Average session length can't be more than your total usage.";
      if (!errors.sessions && !errors.total_usage_minutes && v.total_usage_minutes > 0 && v.sessions < 1)
        errors.sessions = "If you used social media, you had at least 1 session.";
      return { errors, values };
    }

    $("calc-avg").addEventListener("click", () => {
      const total = Number($("total_usage_minutes").value);
      const sessions = Number($("sessions").value);
      if (total >= 0 && sessions > 0 && $("total_usage_minutes").value !== "") {
        $("avg_session_minutes").value = Math.round((total / sessions) * 10) / 10;
        setFieldError("avg_session_minutes", "");
      } else {
        setFieldError("avg_session_minutes", "Enter total usage and a sessions number above 0 first.");
      }
    });

    // Clear a field's error as soon as the user edits it
    FIELDS.forEach((f) => $(f).addEventListener("input", () => setFieldError(f, "")));
    $("reset-btn").addEventListener("click", () => {
      setTimeout(clearErrors, 0);
      $("result-card").classList.add("hidden"); $("result-empty").classList.remove("hidden");
    });

    form.addEventListener("submit", async (event) => {
      event.preventDefault();                 // no page reload
      if (isSubmitting) return;               // no duplicate submissions
      clearErrors();
      const { errors, values } = validate();
      const bad = Object.keys(errors);
      if (bad.length) {
        bad.forEach((f) => setFieldError(f, errors[f]));
        showBanner("Please fix the highlighted fields and try again.");
        $(bad[0]).focus();
        return;
      }
      isSubmitting = true;
      button.disabled = true;
      button.replaceChildren(el("span", { class: "spinner", "aria-hidden": "true" }), "Analyzing...");
      try {
        const data = await api("/predict", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(values),
        });
        renderResult(data);
      } catch (err) {
        // Entered values stay in the form so nothing has to be retyped.
        (err.details || []).forEach((d) => { if (FIELDS.includes(d.field)) setFieldError(d.field, d.message); });
        showBanner(err.message);
      } finally {
        isSubmitting = false;
        button.disabled = false;
        button.textContent = "Analyze";
      }
    });

    function renderResult(data) {
      const c = CAT[data.category];
      const probs = CATS.map((name) => el("div", { class: "prob-row" },
        el("span", {}, name),
        el("div", { class: "bar", role: "presentation" }, el("span", { style: `width:${pct(data.probabilities[name] || 0)};background:${CAT[name].color}` })),
        el("span", {}, pct(data.probabilities[name] || 0))));
      const tips = data.recommendations.tips.map((t) =>
        el(
          "li",
          {},
          el("span", { class: "tag" }, t.tag),
          el("strong", {}, t.title),
          el("p", {}, t.message),
          t.reason
            ? el("p", { class: "muted" }, `Why this? ${t.reason}`)
            : null
        )
      );

      const card = $("result-card");
      card.replaceChildren(
        el("p", { class: "muted", style: "margin:0" }, "Estimated usage pattern"),
        el("div", { class: `result-badge ${c.chip}` }, data.category),
        el("p", { class: "muted" }, `Model confidence: ${pct(data.confidence)}`),
        ...probs,
        el("p", { style: "margin-top:1rem" }, data.recommendations.summary),
        el("h3", {}, "Ideas you can try"),
        el("ul", { class: "tips" }, tips),
        el("div", { class: "hero-actions" }, el("a", { class: "btn btn-primary", href: "dashboard.html" }, "Open dashboard")),
        el("p", { class: "small-print" }, data.disclaimer));
      $("result-empty").classList.add("hidden");
      card.classList.remove("hidden");
      card.scrollIntoView({ behavior: "smooth", block: "nearest" });
    }

    checkHealth();
  }

  // ---------- Dashboard page ----------
  function initDashboard() {
    const stateBox = $("dash-state"), content = $("dash-content"), refresh = $("refresh-btn");
    let loading = false;

    function showState(kind, title, text, withRetry) {
      content.classList.add("hidden"); stateBox.classList.remove("hidden");
      stateBox.replaceChildren(el("h2", {}, title), el("p", {}, text),
        withRetry ? el("button", { class: "btn btn-primary btn-small", type: "button", id: "retry-btn" }, "Try again") : null,
        kind === "empty" ? el("a", { class: "btn btn-primary btn-small", href: "usage.html" }, "Analyze my usage") : null);
      const retry = $("retry-btn"); if (retry) retry.addEventListener("click", load);
    }

    async function load() {
      if (loading) return;
      loading = true; refresh.disabled = true; refresh.textContent = "Refreshing...";
      try {
        const [hist, weekly] = await Promise.all([api("/history?limit=200"), api("/history/weekly")]);
        if (hist.total === 0) {
          showState("empty", "No analyses yet", "Once you run an analysis, your results and trends will show up here.");
        } else {
          stateBox.classList.add("hidden"); content.classList.remove("hidden");
          render(hist, weekly);
        }
        $("updated-at").textContent = "Updated " + new Date().toLocaleTimeString([], { timeStyle: "short" });
      } catch (err) {
        showState("error", "Couldn't load your dashboard", err.message, true);
      } finally {
        loading = false; refresh.disabled = false; refresh.textContent = "Refresh";
      }
    }
    refresh.addEventListener("click", load);

    function chip(category) { return el("span", { class: `chip ${CAT[category].chip}` }, category); }

    function render(hist, weekly) {
      const s = hist.summary, latest = s.latest;
      // Stat cards
      $("stat-grid").replaceChildren(
        ...[["Completed analyses", s.total_analyses], ["Latest category", null], ["Average daily usage", fmtNum(s.averages.total_usage_minutes) + " min"],
        ["Average late-night usage", fmtNum(s.averages.late_night_minutes) + " min"]].map(([label, value]) =>
          el("div", { class: "stat" }, el("div", { class: "label" }, label),
            el("div", { class: "value" }, value === null ? chip(s.latest_category) : value))));

      // Latest analysis
      const rows = [["When", fmtDate(latest.timestamp)], ["Category", null], ["Confidence", pct(latest.confidence)],
      ["Total usage", fmtNum(latest.inputs.total_usage_minutes) + " min"], ["Sessions", latest.inputs.sessions],
      ["Avg session", fmtNum(latest.inputs.avg_session_minutes) + " min"], ["Late-night", fmtNum(latest.inputs.late_night_minutes) + " min"],
      ["Study time", fmtNum(latest.inputs.study_time_minutes) + " min"], ["Usage spikes", latest.inputs.usage_spikes]];
      $("latest-panel").replaceChildren(el("dl", { class: "kv" }, ...rows.flatMap(([k, v]) => [el("dt", {}, k), el("dd", {}, v === null ? chip(latest.category) : v)])));

      drawTrend(hist.records.slice(0, 12).reverse());
      drawDonut(s.category_counts, s.total_analyses);
      drawWeekly(weekly.weeks);
      drawHistory(hist.records.slice(0, 10));
    }

    // ----- Charts (hand-drawn SVG so the project works offline) -----
    const NS = "http://www.w3.org/2000/svg";
    function svg(tag, attrs, ...kids) {
      const n = document.createElementNS(NS, tag);
      for (const [k, v] of Object.entries(attrs || {})) n.setAttribute(k, v);
      kids.flat().forEach((k) => k && n.append(k.nodeType ? k : document.createTextNode(String(k))));
      return n;
    }
    function legend(target, items) {
      target.replaceChildren(...items.map(([color, text]) => el("span", {}, el("i", { style: `background:${color}` }), text)));
    }

    function drawTrend(records) {
      const series = [["total_usage_minutes", "Total usage", "#4b3fc4"], ["late_night_minutes", "Late-night", "#d9506c"], ["study_time_minutes", "Study time", "#1f8a70"]];
      const W = 560, H = 260, m = { l: 44, r: 12, t: 12, b: 28 };
      const maxY = Math.max(10, ...records.flatMap((r) => series.map(([k]) => r.inputs[k])));
      const yTop = Math.ceil(maxY / 60) * 60;
      const x = (i) => m.l + (records.length === 1 ? (W - m.l - m.r) / 2 : (i * (W - m.l - m.r)) / (records.length - 1));
      const y = (v) => m.t + (H - m.t - m.b) * (1 - v / yTop);
      const parts = [];
      for (let t = 0; t <= 4; t++) {
        const v = (yTop * t) / 4;
        parts.push(svg("line", { x1: m.l, x2: W - m.r, y1: y(v), y2: y(v), stroke: "#d9e5e2" }),
          svg("text", { x: m.l - 8, y: y(v) + 4, "text-anchor": "end", "font-size": 11, fill: "#3d555c" }, Math.round(v)));
      }
      records.forEach((r, i) => {
        if (records.length <= 12) parts.push(svg("text", { x: x(i), y: H - 8, "text-anchor": "middle", "font-size": 11, fill: "#3d555c" }, i + 1));
      });
      for (const [key, , color] of series) {
        const pts = records.map((r, i) => `${x(i)},${y(r.inputs[key])}`).join(" ");
        parts.push(svg("polyline", { points: pts, fill: "none", stroke: color, "stroke-width": 3, "stroke-linejoin": "round", "stroke-linecap": "round" }));
        records.forEach((r, i) => parts.push(svg("circle", { cx: x(i), cy: y(r.inputs[key]), r: 4, fill: color }, svg("title", {}, `${key.replace(/_/g, " ")}: ${r.inputs[key]} min`))));
      }
      $("trend-chart").replaceChildren(svg("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": "Line chart of minutes for your most recent analyses, oldest on the left" }, parts));
      legend($("trend-legend"), series.map(([, name, color]) => [color, name]).concat([["#9aa9ad", "Minutes by analysis (1 = oldest shown)"]]));
    }

    function drawDonut(counts, total) {
      const R = 80, C = 2 * Math.PI * R; let offset = 0;
      const arcs = CATS.filter((c) => counts[c] > 0).map((c) => {
        const len = (counts[c] / total) * C;
        const node = svg("circle", {
          cx: 110, cy: 110, r: R, fill: "none", stroke: CAT[c].color, "stroke-width": 28,
          "stroke-dasharray": `${len} ${C - len}`, "stroke-dashoffset": -offset, transform: "rotate(-90 110 110)"
        }, svg("title", {}, `${c}: ${counts[c]}`));
        offset += len; return node;
      });
      $("donut-chart").replaceChildren(svg("svg", { viewBox: "0 0 220 220", role: "img", "aria-label": "Donut chart of analyses by category" },
        svg("circle", { cx: 110, cy: 110, r: R, fill: "none", stroke: "#e7efed", "stroke-width": 28 }), arcs,
        svg("text", { x: 110, y: 114, "text-anchor": "middle", "font-size": 30, "font-weight": 700, fill: "#10272e" }, total),
        svg("text", { x: 110, y: 136, "text-anchor": "middle", "font-size": 12, fill: "#3d555c" }, total === 1 ? "analysis" : "analyses")));
      legend($("donut-legend"), CATS.map((c) => [CAT[c].color, `${c}: ${counts[c]}`]));
    }

    function drawWeekly(weeks) {
      if (!weeks.length) { $("weekly-table").replaceChildren(el("p", { class: "muted" }, "No weekly data yet.")); return; }
      const head = ["Week of", "Analyses", "Avg usage", "Avg late-night", "Avg study", "Mix"];
      const body = weeks.slice().reverse().map((w) => el("tr", {},
        el("td", {}, fmtDay(w.week_start)), el("td", {}, w.analyses), el("td", {}, fmtNum(w.avg_total_usage_minutes) + " min"),
        el("td", {}, fmtNum(w.avg_late_night_minutes) + " min"), el("td", {}, fmtNum(w.avg_study_time_minutes) + " min"),
        el("td", {}, el("div", { class: "week-bar", role: "img", "aria-label": CATS.map((c) => `${c} ${w.category_counts[c]}`).join(", ") },
          CATS.map((c) => el("span", { style: `width:${(w.category_counts[c] / w.analyses) * 100}%;background:${CAT[c].color}` }))))));
      $("weekly-table").replaceChildren(el("table", {}, el("thead", {}, el("tr", {}, head.map((h) => el("th", { scope: "col" }, h)))), el("tbody", {}, body)));
    }

    function drawHistory(records) {
      const head = ["Date", "Category", "Total", "Sessions", "Late-night", "Study", "Spikes", "Confidence"];
      const body = records.map((r) => el("tr", {}, el("td", {}, fmtDate(r.timestamp)), el("td", {}, chip(r.category)),
        el("td", {}, fmtNum(r.inputs.total_usage_minutes)), el("td", {}, r.inputs.sessions), el("td", {}, fmtNum(r.inputs.late_night_minutes)),
        el("td", {}, fmtNum(r.inputs.study_time_minutes)), el("td", {}, r.inputs.usage_spikes), el("td", {}, pct(r.confidence))));
      $("history-table").replaceChildren(el("table", {}, el("thead", {}, el("tr", {}, head.map((h) => el("th", { scope: "col" }, h)))), el("tbody", {}, body)));
    }

    load();
  }

  const page = document.body.dataset.page;
  if (page === "usage") initUsagePage();
  if (page === "dashboard") initDashboard();
})();
