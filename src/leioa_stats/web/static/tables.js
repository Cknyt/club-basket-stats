// Tablas inteligentes: ordenación al clic, mapa de calor por columna y sombra de scroll.
(function () {
  "use strict";

  var HIGHER_BETTER = {
    "NETO": true, "NETO aj.": true, "ORtg": true, "eFG%": true, "TS%": true,
    "+/-": true, "Dif.": true, "DIF/PJ": true, "PTS/100 pos.": true, "RO%": true,
    "PTS/PJ": true, "VAL": true
  };
  var LOWER_BETTER = {
    "DRtg": true, "PER%": true, "PER/40": true, "Encajados/PJ": true,
    "PER% dif.": true, "RO rival/100 dif.": true
  };

  function parseValue(text) {
    var clean = text.replace(/%/g, "").trim();
    if (!clean || clean === "–" || clean === "-") return null;
    // Soporta formato español "12,4", "+5,1", "1.234,5".
    if (/^[+-]?\d{1,3}(\.\d{3})*(,\d+)?$/.test(clean) || /^[+-]?\d+(,\d+)?$/.test(clean)) {
      var n = parseFloat(clean.replace(/\./g, "").replace(",", "."));
      if (!isNaN(n)) return n;
    }
    return clean.toLowerCase();
  }

  function applyHeatmap(table) {
    var headers = table.querySelectorAll("thead tr:last-child th");
    var rows = Array.prototype.slice.call(table.querySelectorAll("tbody tr"));
    if (rows.length < 3) return;
    headers.forEach(function (th, colIdx) {
      var label = th.textContent.replace(/\?/g, "").trim();
      var isHigh = HIGHER_BETTER[label];
      var isLow = LOWER_BETTER[label];
      if (!isHigh && !isLow) return;
      var vals = [];
      rows.forEach(function (tr) {
        var cell = tr.children[colIdx];
        if (!cell) return;
        var v = parseValue(cell.textContent);
        if (typeof v === "number") vals.push({ cell: cell, v: v });
      });
      if (vals.length < 3) return;
      var nums = vals.map(function (x) { return x.v; });
      var min = Math.min.apply(null, nums);
      var max = Math.max.apply(null, nums);
      if (max === min) return;
      vals.forEach(function (item) {
        var ratio = (item.v - min) / (max - min); // 0..1
        var score = isLow ? 1 - ratio : ratio;
        if (score >= 0.72) {
          var alpha = (0.08 + 0.14 * ((score - 0.72) / 0.28)).toFixed(2);
          item.cell.style.backgroundColor = "rgba(21, 128, 61, " + alpha + ")";
        } else if (score <= 0.28) {
          var alphaBad = (0.07 + 0.13 * ((0.28 - score) / 0.28)).toFixed(2);
          item.cell.style.backgroundColor = "rgba(185, 28, 28, " + alphaBad + ")";
        }
      });
    });
  }

  function makeSortable(table) {
    if (table.matches(".compare")) return;
    var headerRow = table.querySelector("thead tr:last-child");
    var tbody = table.querySelector("tbody");
    if (!headerRow || !tbody || tbody.children.length < 2) return;
    var headers = Array.prototype.slice.call(headerRow.children);
    headers.forEach(function (th, colIdx) {
      th.classList.add("sortable");
      th.addEventListener("click", function (e) {
        if (e.target.closest("button.info")) return;
        var current = th.getAttribute("data-sort");
        var next = current === "desc" ? "asc" : "desc";
        headers.forEach(function (h) { h.removeAttribute("data-sort"); });
        th.setAttribute("data-sort", next);
        var rows = Array.prototype.slice.call(tbody.children);
        rows.sort(function (a, b) {
          var va = parseValue(a.children[colIdx] ? a.children[colIdx].textContent : "");
          var vb = parseValue(b.children[colIdx] ? b.children[colIdx].textContent : "");
          if (va === null && vb === null) return 0;
          if (va === null) return 1;
          if (vb === null) return -1;
          if (typeof va === "number" && typeof vb === "number") {
            return next === "asc" ? va - vb : vb - va;
          }
          return next === "asc"
            ? String(va).localeCompare(String(vb), "es")
            : String(vb).localeCompare(String(va), "es");
        });
        rows.forEach(function (r) { tbody.appendChild(r); });
      });
    });
  }

  Array.prototype.forEach.call(document.querySelectorAll("table.data"), function (table) {
    makeSortable(table);
    applyHeatmap(table);
  });

  Array.prototype.forEach.call(document.querySelectorAll(".table-wrap"), function (wrap) {
    function syncScroll() {
      wrap.classList.toggle("is-scrolled", wrap.scrollLeft > 4);
    }
    wrap.addEventListener("scroll", syncScroll, { passive: true });
    syncScroll();
  });
})();
