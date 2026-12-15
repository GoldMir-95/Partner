/* ANANTA Hub — 무기 피해 / TTK 계산기 (의존성 없음)
   데이터: window.__CALC__ (data/weapons_sample.json 에서 build.py가 주입) */
(function () {
  "use strict";

  var cfg = window.__CALC__;
  if (!cfg) return;

  var $ = function (id) { return document.getElementById(id); };
  var lang = document.documentElement.getAttribute("lang") || "en";

  var numFmt = new Intl.NumberFormat(lang, { maximumFractionDigits: 2 });
  var intFmt = new Intl.NumberFormat(lang, { maximumFractionDigits: 0 });

  function nf(value) { return numFmt.format(value); }
  function nf0(value) { return intFmt.format(value); }

  function num(v, fallback) {
    var n = parseFloat(v);
    return isFinite(n) ? n : (fallback || 0);
  }

  function pct(v) {
    return (v * 100).toFixed(1) + "%";
  }

  function readInputs() {
    return {
      base: Math.max(0, num($("in-base").value)),
      pellets: Math.max(1, num($("in-pellets") ? $("in-pellets").value : 1, 1)),
      rpm: Math.max(0, num($("in-rpm").value)),
      critRate: Math.min(1, Math.max(0, num($("in-crit-rate").value) / 100)),
      critMult: Math.max(1, num($("in-crit-mult").value, 1)),
      defense: Math.max(0, num($("in-defense").value)),
      k: Math.max(1, num($("in-k").value, 1000)),
      resistance: Math.min(0.95, Math.max(0, num($("in-resistance").value) / 100)),
      hp: Math.max(1, num($("in-hp").value, 1))
    };
  }

  function compute(w, shared) {
    var base = w.base * (w.pellets || 1);
    var critFactor = 1 + w.critRate * (w.critMult - 1);
    var mitigation = shared.defense / (shared.defense + shared.k);
    var nonCritDps = base * (w.rpm / 60);
    var expectedDps = nonCritDps * critFactor;
    var mult = (1 - mitigation) * (1 - shared.resistance);
    var effPerShot = base * critFactor * mult;
    var effDps = expectedDps * mult;
    return {
      mitigation: mitigation,
      nonCritDps: nonCritDps,
      expectedDps: expectedDps,
      effDps: effDps,
      ttk: effDps > 0 ? shared.hp / effDps : Infinity,
      shots: effPerShot > 0 ? Math.ceil(shared.hp / effPerShot) : Infinity
    };
  }

  function setText(id, value) {
    var el = $(id);
    if (el) el.textContent = value;
  }

  function render() {
    var shared = readInputs();
    var active = compute({
      base: shared.base,
      pellets: shared.pellets,
      rpm: shared.rpm,
      critRate: shared.critRate,
      critMult: shared.critMult
    }, shared);

    setText("out-noncrit", nf(nonCritDpsRounded(active.nonCritDps)));
    setText("out-expected", nf(nonCritDpsRounded(active.expectedDps)));
    setText("out-effective", nf(nonCritDpsRounded(active.effDps)));
    setText("out-ttk", isFinite(active.ttk) ? nf(active.ttk) : "—");
    setText("out-shots", isFinite(active.shots) ? nf0(active.shots) : "—");
    setText("out-mitigation", pct(active.mitigation));

    renderTable(shared);
    renderChart(shared);
  }

  function nonCritDpsRounded(v) {
    return Math.round(v * 100) / 100;
  }

  function renderTable(shared) {
    var body = $("compare-body");
    if (!body) return;
    body.innerHTML = "";
    cfg.weapons.forEach(function (w) {
      var r = compute(w, shared);
      var tr = document.createElement("tr");
      if (w.id === cfg.activeId) tr.className = "is-active";
      var cells = [
        w.name,
        nf0(w.base * (w.pellets || 1)),
        nf0(w.rpm),
        Math.round(w.critRate * 100) + "% / " + w.critMult.toFixed(1) + "x",
        nf(nonCritDpsRounded(r.effDps)),
        isFinite(r.ttk) ? nf(r.ttk) + " " + cfg.unit : "—"
      ];
      cells.forEach(function (value, i) {
        var td = document.createElement("td");
        if (i >= 1) td.className = "num";
        td.textContent = value;
        tr.appendChild(td);
      });
      body.appendChild(tr);
    });
  }

  function renderChart(shared) {
    var chart = $("chart");
    if (!chart) return;
    var rows = cfg.weapons.map(function (w) {
      var r = compute(w, shared);
      return { id: w.id, name: w.name, ttk: r.ttk };
    });
    var finite = rows.filter(function (r) { return isFinite(r.ttk); });
    var max = finite.reduce(function (m, r) { return Math.max(m, r.ttk); }, 0);
    chart.innerHTML = "";
    rows.forEach(function (r) {
      var row = document.createElement("div");
      row.className = "chart-row" + (r.id === cfg.activeId ? " is-active" : "");
      var width = isFinite(r.ttk) && max > 0 ? Math.max(2, (r.ttk / max) * 100) : 0;
      row.innerHTML =
        '<span class="chart-label"></span>' +
        '<span class="chart-track"><span class="chart-bar" style="width:' + width.toFixed(1) + '%"></span></span>' +
        '<span class="chart-value"></span>';
      row.querySelector(".chart-label").textContent = r.name;
      row.querySelector(".chart-value").textContent = isFinite(r.ttk) ? nf(r.ttk) + " " + cfg.unit : "—";
      chart.appendChild(row);
    });
  }

  function applyWeapon(id) {
    var w = null;
    for (var i = 0; i < cfg.weapons.length; i++) {
      if (cfg.weapons[i].id === id) { w = cfg.weapons[i]; break; }
    }
    if (!w) return;
    cfg.activeId = w.id;
    $("in-base").value = w.base;
    if ($("in-pellets")) $("in-pellets").value = w.pellets || 1;
    $("in-rpm").value = w.rpm;
    $("in-crit-rate").value = Math.round(w.critRate * 1000) / 10;
    $("in-crit-mult").value = w.critMult;
    render();
  }

  function applyTarget(id) {
    var t = null;
    for (var i = 0; i < cfg.targets.length; i++) {
      if (cfg.targets[i].id === id) { t = cfg.targets[i]; break; }
    }
    if (!t) return;
    $("in-defense").value = t.defense;
    $("in-resistance").value = Math.round(t.resistance * 1000) / 10;
    $("in-hp").value = t.hp;
    render();
  }

  var inputs = ["in-base", "in-pellets", "in-rpm", "in-crit-rate", "in-crit-mult", "in-defense", "in-k", "in-resistance", "in-hp"];
  inputs.forEach(function (id) {
    var el = $(id);
    if (el) {
      el.addEventListener("input", render);
      el.addEventListener("change", render);
    }
  });

  var preset = $("in-preset");
  if (preset) preset.addEventListener("change", function () { applyWeapon(preset.value); });

  var target = $("in-target");
  if (target) target.addEventListener("change", function () { applyTarget(target.value); });

  var reset = $("btn-reset");
  if (reset) {
    reset.addEventListener("click", function () {
      if (preset) preset.value = cfg.weapons[0].id;
      if (target) target.value = cfg.targets[0].id;
      $("in-k").value = cfg.defenseConstant;
      applyWeapon(cfg.weapons[0].id);
      applyTarget(cfg.targets[0].id);
    });
  }

  render();
})();
