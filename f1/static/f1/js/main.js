/* DRS & DRAMA — frontend interactions */
(function () {
  "use strict";

  var reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  /* ---------- Mobile navigation ---------- */
  var toggle = document.getElementById("nav-toggle");
  var nav = document.getElementById("primary-nav");

  function closeNav() {
    if (!nav || !toggle) return;
    nav.classList.remove("is-open");
    toggle.setAttribute("aria-expanded", "false");
    toggle.setAttribute("aria-label", "Open menu");
  }

  if (toggle && nav) {
    toggle.addEventListener("click", function () {
      var open = nav.classList.toggle("is-open");
      toggle.setAttribute("aria-expanded", open ? "true" : "false");
      toggle.setAttribute("aria-label", open ? "Close menu" : "Open menu");
    });
    nav.querySelectorAll("a").forEach(function (link) {
      link.addEventListener("click", closeNav);
    });
    document.addEventListener("keydown", function (event) {
      if (event.key === "Escape") closeNav();
    });
  }

  /* ---------- Header elevation ---------- */
  var header = document.getElementById("site-header");
  function onScroll() {
    if (!header) return;
    header.classList.toggle("is-scrolled", window.scrollY > 24);
  }
  window.addEventListener("scroll", onScroll, { passive: true });
  onScroll();

  /* ---------- Auto-submitting selects ---------- */
  document.querySelectorAll("[data-autosubmit]").forEach(function (select) {
    select.addEventListener("change", function () {
      if (select.form) select.form.submit();
    });
  });

  /* ---------- Filters (tables + circuit grid) ---------- */
  var filters = {};

  function matchesFilters(item) {
    var name = (item.getAttribute("data-name") || item.textContent || "").toLowerCase();
    var country = (item.getAttribute("data-country") || "").toLowerCase();
    for (var key in filters) {
      if (!Object.prototype.hasOwnProperty.call(filters, key)) continue;
      var value = (filters[key] || "").toLowerCase().trim();
      if (!value) continue;
      if (key.indexOf("country:") === 0) {
        if (country !== value) return false;
      } else if (name.indexOf(value) === -1) {
        return false;
      }
    }
    return true;
  }

  function targetItems(target) {
    if (!target) return [];
    if (target.tagName === "TABLE" || target.querySelector("tbody")) {
      return Array.prototype.slice.call(target.querySelectorAll("tbody tr"));
    }
    return Array.prototype.slice.call(target.children).filter(function (el) {
      return el.nodeType === 1 && el.hasAttribute("data-name");
    });
  }

  function applyFilter(targetSelector) {
    var target = document.querySelector(targetSelector);
    if (!target) return;
    var items = targetItems(target);
    var visible = 0;
    items.forEach(function (item) {
      var show = matchesFilters(item);
      item.hidden = !show;
      if (show) visible += 1;
    });
    var key = targetSelector;
    var countEl = document.querySelector(
      targetSelector === "#driver-table" || targetSelector === "#driver-grid" ? "#driver-count" :
      targetSelector === "#team-table" ? "#team-count" :
      targetSelector === "#circuit-grid" ? "#circuit-count" : ""
    );
    if (countEl) {
      var noun = targetSelector === "#circuit-grid" ? "circuits" : targetSelector === "#team-table" ? "teams" : "drivers";
      countEl.textContent = visible + " " + noun;
    }
    if (targetSelector === "#circuit-grid") {
      var empty = document.getElementById("circuit-empty");
      if (empty) empty.hidden = visible !== 0;
    }
    if (targetSelector === "#driver-grid") {
      var emptyDrivers = document.getElementById("driver-empty");
      if (emptyDrivers) emptyDrivers.hidden = visible !== 0;
    }
  }

  document.querySelectorAll("[data-filter-target]").forEach(function (input) {
    var target = input.getAttribute("data-filter-target");
    filters[input.id] = "";
    input.addEventListener("input", function () {
      filters[input.id] = input.value;
      applyFilter(target);
    });
  });

  document.querySelectorAll("[data-filter-select]").forEach(function (select) {
    var target = select.getAttribute("data-filter-select");
    filters["country:" + select.id] = "";
    select.addEventListener("change", function () {
      filters["country:" + select.id] = select.value;
      applyFilter(target);
    });
  });

  /* ---------- Sorting (directory tables) ---------- */
  document.querySelectorAll(".sort-group").forEach(function (group) {
    var targetSelector = group.getAttribute("data-sort-target");
    var table = document.querySelector(targetSelector);
    if (!table) return;
    var body = table.querySelector("tbody");
    var rows;
    if (body) {
      rows = Array.prototype.slice.call(body.querySelectorAll("tr"));
    } else {
      // Grids (the driver photocards) sort their direct children instead of rows.
      body = table;
      rows = Array.prototype.slice.call(table.children).filter(function (el) {
        return el.nodeType === 1;
      });
    }
    var initial = rows.slice();

    function value(row, key) {
      if (key === "name") return row.getAttribute("data-name") || "";
      return parseFloat(row.getAttribute("data-" + key)) || 0;
    }

    group.querySelectorAll("[data-sort]").forEach(function (button) {
      button.addEventListener("click", function () {
        group.querySelectorAll("[data-sort]").forEach(function (other) {
          other.classList.toggle("is-active", other === button);
        });
        var key = button.getAttribute("data-sort");
        var sorted;
        if (key === "default") {
          sorted = initial.slice();
        } else if (key === "name") {
          sorted = rows.slice().sort(function (a, b) {
            return value(a, "name").localeCompare(value(b, "name"));
          });
        } else {
          sorted = rows.slice().sort(function (a, b) {
            return value(b, key) - value(a, key) || value(b, "wins") - value(a, "wins");
          });
        }
        sorted.forEach(function (row) { body.appendChild(row); });
      });
    });
  });

  /* ---------- Drama page filters ---------- */
  var dramaChips = document.querySelectorAll("[data-drama-cat]");
  var dramaList = document.getElementById("story-list");

  if (dramaChips.length && dramaList) {
    var dramaCards = Array.prototype.slice.call(dramaList.querySelectorAll(".story-card"));
    var dramaFeature = document.getElementById("drama-feature");
    var dramaCount = document.getElementById("drama-count");
    var dramaCat = "all";

    function renderDrama() {
      var visible = 0;
      dramaCards.forEach(function (card) {
        var show = dramaCat === "all" || card.getAttribute("data-category") === dramaCat;
        card.hidden = !show;
        if (show) visible += 1;
      });
      if (dramaFeature) {
        var featureCat = dramaFeature.getAttribute("data-category");
        dramaFeature.hidden = !(dramaCat === "all" || dramaCat === featureCat);
      }
      if (dramaCount) dramaCount.textContent = visible + (visible === 1 ? " story" : " stories");
    }

    dramaChips.forEach(function (chip) {
      chip.addEventListener("click", function () {
        dramaCat = chip.getAttribute("data-drama-cat");
        dramaChips.forEach(function (other) {
          other.classList.toggle("is-active", other === chip);
        });
        renderDrama();
      });
    });

    document.querySelectorAll("[data-drama-sort]").forEach(function (button) {
      button.addEventListener("click", function () {
        var mode = button.getAttribute("data-drama-sort");
        document.querySelectorAll("[data-drama-sort]").forEach(function (other) {
          other.classList.toggle("is-active", other === button);
        });
        var sorted = dramaCards.slice().sort(function (a, b) {
          var aVal = mode === "heat" ? a.getAttribute("data-heat") : a.getAttribute("data-order");
          var bVal = mode === "heat" ? b.getAttribute("data-heat") : b.getAttribute("data-order");
          aVal = parseFloat(aVal) || 0;
          bVal = parseFloat(bVal) || 0;
          return mode === "heat" ? bVal - aVal : aVal - bVal;
        });
        sorted.forEach(function (card) { dramaList.appendChild(card); });
      });
    });
  }

  /* ---------- Records page chips ---------- */
  var recordChips = document.querySelectorAll("[data-record-cat]");
  if (recordChips.length) {
    var recordPanels = document.querySelectorAll("[data-record-panel]");
    recordChips.forEach(function (chip) {
      chip.addEventListener("click", function () {
        var key = chip.getAttribute("data-record-cat");
        recordChips.forEach(function (other) {
          other.classList.toggle("is-active", other === chip);
        });
        recordPanels.forEach(function (panel) {
          panel.classList.toggle("record-board--hidden", panel.getAttribute("data-record-panel") !== key);
        });
      });
    });
  }

  /* ---------- Driver cards: first click opens the summary ---------- */
  document.querySelectorAll(".photo-card").forEach(function (card) {
    var overlay = card.querySelector(".photo-card-overlay");
    var link = card.querySelector(".photo-card-link");
    if (!overlay) return;

    card.addEventListener("click", function (event) {
      if (card.classList.contains("is-open")) return;
      event.preventDefault();
      card.classList.add("is-open");
      overlay.hidden = false;
    });

    overlay.addEventListener("click", function () {
      if (link) window.location.href = link.getAttribute("href");
    });
  });

  document.addEventListener("keydown", function (event) {
    if (event.key !== "Escape") return;
    document.querySelectorAll(".photo-card.is-open").forEach(function (card) {
      card.classList.remove("is-open");
      var overlay = card.querySelector(".photo-card-overlay");
      if (overlay) overlay.hidden = true;
    });
  });

  /* ---------- Reveal on scroll ---------- */
  var revealTargets = document.querySelectorAll(
    ".driver-card, .photo-card, .circuit-card, .team-feature, .champion-mini, .story-card, .stat-tile, .record-panel, .panel, .podium-card"
  );

  if (!reduceMotion && "IntersectionObserver" in window) {
    var observer = new IntersectionObserver(function (entries) {
      entries.forEach(function (entry) {
        if (!entry.isIntersecting) return;
        entry.target.classList.add("is-visible");
        observer.unobserve(entry.target);
      });
    }, { rootMargin: "0px 0px -8% 0px", threshold: 0.05 });

    revealTargets.forEach(function (el, index) {
      el.classList.add("reveal");
      el.style.transitionDelay = Math.min(index % 6, 5) * 35 + "ms";
      observer.observe(el);
    });
  }

  /* ---------- Stat count-up ---------- */
  if (!reduceMotion && "IntersectionObserver" in window) {
    var counters = document.querySelectorAll(".strip-value, .page-stat-row strong");
    var countObserver = new IntersectionObserver(function (entries) {
      entries.forEach(function (entry) {
        if (!entry.isIntersecting) return;
        var el = entry.target;
        var raw = el.textContent.trim();
        var target = parseInt(raw.replace(/[^0-9]/g, ""), 10);
        if (!target || raw.indexOf(",") !== -1) { countObserver.unobserve(el); return; }
        var start = performance.now();
        var duration = 900;
        function frame(now) {
          var progress = Math.min((now - start) / duration, 1);
          var eased = 1 - Math.pow(1 - progress, 3);
          el.textContent = Math.round(target * eased).toLocaleString("en-US");
          if (progress < 1) requestAnimationFrame(frame);
        }
        requestAnimationFrame(frame);
        countObserver.unobserve(el);
      });
    }, { threshold: 0.6 });
    counters.forEach(function (el) { countObserver.observe(el); });
  }
})();
