// Ayudas de navegación de todas las páginas. Sin JavaScript la página se ve entera y bien;
// esto solo la hace más cómoda:
// - Índice "En esta página" con las secciones (las que tienen id y título).
// - Al llegar a una sección por enlace (#id), si estaba plegada se abre.
// - En el móvil, las tablas con muchas columnas enseñan solo las primeras y un botón para
//   ver todas.
// - Botón "Imprimir" (página de la previa).
(function () {
  "use strict";
  var main = document.querySelector("main");
  if (!main) return;

  // Índice de la página.
  var sections = Array.prototype.filter.call(
    main.querySelectorAll("section[id]"),
    function (s) { return s.querySelector("h2") && s.id !== "glosario"; }
  );
  if (sections.length >= 3) {
    var nav = document.createElement("nav");
    nav.className = "toc";
    nav.setAttribute("aria-label", "En esta página");
    var label = document.createElement("span");
    label.textContent = "En esta página";
    nav.appendChild(label);
    sections.forEach(function (s) {
      var a = document.createElement("a");
      a.href = "#" + s.id;
      a.textContent = s.querySelector("h2").textContent.trim();
      nav.appendChild(a);
    });
    var folds = main.querySelectorAll("section.fold > details");
    if (folds.length >= 2) {
      var toggleAll = document.createElement("button");
      toggleAll.type = "button";
      toggleAll.className = "toc-toggle-all";
      toggleAll.textContent = "Expandir todo";
      toggleAll.addEventListener("click", function () {
        var anyClosed = Array.prototype.some.call(folds, function (d) { return !d.open; });
        Array.prototype.forEach.call(folds, function (d) { d.open = anyClosed; });
        toggleAll.textContent = anyClosed ? "Plegar todo" : "Expandir todo";
      });
      nav.appendChild(toggleAll);
    }
    // Después de la cabecera de la página (la primera tarjeta o bloque).
    var first = main.firstElementChild;
    while (first && (first.matches("p.back") || first.matches("script"))) {
      first = first.nextElementSibling;
    }
    main.insertBefore(nav, first ? first.nextElementSibling : main.firstChild);
    main.classList.add("has-toc");

    if (window.IntersectionObserver) {
      var links = nav.querySelectorAll("a");
      var spy = new IntersectionObserver(
        function (entries) {
          entries.forEach(function (entry) {
            if (entry.isIntersecting) {
              var id = "#" + entry.target.id;
              links.forEach(function (a) {
                a.setAttribute("aria-current", a.getAttribute("href") === id ? "true" : "false");
              });
            }
          });
        },
        { rootMargin: "-20% 0px -65% 0px" }
      );
      sections.forEach(function (s) { spy.observe(s); });
    }
  }

  // Abre la sección plegada a la que apunta el enlace.
  function openTarget() {
    var id = decodeURIComponent(location.hash.slice(1));
    if (!id) return;
    var target = document.getElementById(id);
    if (!target) return;
    var details = target.matches("details") ? target : target.querySelector("details");
    for (var el = target; el; el = el.parentElement) {
      if (el.tagName === "DETAILS") el.open = true;
    }
    if (details && !details.open) details.open = true;
    target.scrollIntoView();
  }
  window.addEventListener("hashchange", openTarget);
  openTarget();

  // Un gráfico dibujado dentro de una sección plegada no sabe su ancho: al abrirla, se ajusta.
  document.addEventListener("toggle", function (event) {
    var details = event.target;
    if (!details.open || !window.Plotly) return;
    Array.prototype.forEach.call(details.querySelectorAll(".plotly-graph-div"), function (g) {
      window.Plotly.Plots.resize(g);
    });
  }, true);

  // Tablas anchas en el móvil: primeras columnas y botón para ver todas.
  var VISIBLE = 4; // columnas además de la primera (nombre)
  if (window.matchMedia("(max-width: 699px)").matches) {
    Array.prototype.forEach.call(document.querySelectorAll("table.data"), function (table) {
      var header = table.querySelector("thead tr:last-child");
      if (!header || header.children.length <= VISIBLE + 2 || table.matches(".compare")) return;
      table.classList.add("compact");
      var button = document.createElement("button");
      button.type = "button";
      button.className = "more-columns";
      var hidden = header.children.length - VISIBLE - 1;
      button.textContent = "Ver las " + hidden + " columnas que faltan";
      button.addEventListener("click", function () {
        var compact = table.classList.toggle("compact");
        button.textContent = compact
          ? "Ver las " + hidden + " columnas que faltan"
          : "Ver menos columnas";
      });
      var wrap = table.closest(".table-wrap") || table;
      wrap.parentNode.insertBefore(button, wrap.nextSibling);
    });
  }

  // Imprimir: abre todo lo plegado antes de imprimir.
  Array.prototype.forEach.call(document.querySelectorAll("[data-print]"), function (button) {
    button.hidden = false;
    button.addEventListener("click", function () { window.print(); });
  });
  window.addEventListener("beforeprint", function () {
    Array.prototype.forEach.call(document.querySelectorAll("main details"), function (d) {
      if (!d.closest(".glossary") && !d.closest(".how")) d.open = true;
    });
  });

  // Conmutador modo claro / oscuro ("Modo Sala de Vídeo").
  var themeBtn = document.getElementById("theme-toggle");
  if (themeBtn) {
    function syncThemeBtn() {
      var dark = document.documentElement.getAttribute("data-theme") === "dark";
      themeBtn.textContent = dark ? "☀" : "☾";
      themeBtn.setAttribute("aria-pressed", dark ? "true" : "false");
    }
    themeBtn.hidden = false;
    syncThemeBtn();
    themeBtn.addEventListener("click", function () {
      var dark = document.documentElement.getAttribute("data-theme") === "dark";
      var next = dark ? "light" : "dark";
      if (next === "dark") {
        document.documentElement.setAttribute("data-theme", "dark");
      } else {
        document.documentElement.removeAttribute("data-theme");
      }
      try { localStorage.setItem("theme", next); } catch (e) {}
      syncThemeBtn();
    });
  }

  // Hoja "Más" en navegación móvil.
  var moreBtn = document.getElementById("more-nav-btn");
  var moreSheet = document.getElementById("more-nav-sheet");
  if (moreBtn && moreSheet) {
    moreBtn.addEventListener("click", function () {
      var open = !moreSheet.hidden;
      moreSheet.hidden = open;
      moreBtn.setAttribute("aria-expanded", open ? "false" : "true");
    });
    moreSheet.addEventListener("click", function (e) {
      if (e.target === moreSheet) {
        moreSheet.hidden = true;
        moreBtn.setAttribute("aria-expanded", "false");
      }
    });
  }

  // Buscador rápido (search.json).
  var searchBtn = document.getElementById("search-open");
  var searchModal = document.getElementById("search-modal");
  var searchInput = document.getElementById("search-input");
  var searchResults = document.getElementById("search-results");
  var searchClose = document.getElementById("search-close");
  if (searchBtn && searchModal && searchInput && searchResults) {
    var items = null;
    var root = searchModal.getAttribute("data-root") || "";
    function renderResults(query) {
      if (!items) return;
      var q = query.trim().toLowerCase();
      var matches = q
        ? items.filter(function (i) {
            return i.label.toLowerCase().indexOf(q) !== -1 || i.sub.toLowerCase().indexOf(q) !== -1;
          }).slice(0, 12)
        : items.slice(0, 8);
      searchResults.innerHTML = "";
      matches.forEach(function (m) {
        var li = document.createElement("li");
        var a = document.createElement("a");
        a.href = root + m.url;
        var span = document.createElement("span");
        span.textContent = m.label;
        var small = document.createElement("small");
        small.textContent = m.sub;
        a.appendChild(span);
        a.appendChild(small);
        li.appendChild(a);
        searchResults.appendChild(li);
      });
    }
    function openSearch() {
      searchModal.hidden = false;
      searchInput.focus();
      if (!items && window.fetch) {
        fetch(root + "search.json")
          .then(function (r) { return r.json(); })
          .then(function (data) { items = data; renderResults(searchInput.value); })
          .catch(function () { items = []; });
      } else {
        renderResults(searchInput.value);
      }
    }
    function closeSearch() { searchModal.hidden = true; }
    searchBtn.hidden = false;
    searchBtn.addEventListener("click", openSearch);
    if (searchClose) searchClose.addEventListener("click", closeSearch);
    searchModal.addEventListener("click", function (e) { if (e.target === searchModal) closeSearch(); });
    searchInput.addEventListener("input", function () { renderResults(searchInput.value); });
    document.addEventListener("keydown", function (e) {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        openSearch();
      } else if (e.key === "Escape" && !searchModal.hidden) {
        closeSearch();
      }
    });
  }

  // Selector Zonas | Tiros individuales.
  Array.prototype.forEach.call(document.querySelectorAll(".shot-tabs"), function (group) {
    var parent = group.parentElement;
    var btns = group.querySelectorAll("[data-shot-view]");
    btns.forEach(function (btn) {
      btn.addEventListener("click", function () {
        var view = btn.getAttribute("data-shot-view");
        btns.forEach(function (b) { b.setAttribute("aria-pressed", b === btn ? "true" : "false"); });
        Array.prototype.forEach.call(parent.querySelectorAll("[data-shot-panel]"), function (panel) {
          var show = panel.getAttribute("data-shot-panel") === view;
          panel.hidden = !show;
          if (show && window.Plotly) {
            Array.prototype.forEach.call(panel.querySelectorAll(".plotly-graph-div"), function (g) {
              window.Plotly.Plots.resize(g);
            });
          }
        });
      });
    });
  });
})();
