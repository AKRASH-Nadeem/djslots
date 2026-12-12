/* djslots DEBUG overlay: production-grade viewport overlay with capture-phase scroll sync,
 * rAF coalescing, element-union bounds, hidden-ancestor suppression, non-occluding labels,
 * and ancestor overflow clipping.
 */
(function () {
  "use strict";

  var params = new URLSearchParams(window.location.search);
  var toggle = params.get("slots");
  if (toggle === "1") {
    document.cookie = "djslots_overlay=1; path=/; SameSite=Lax";
  } else if (toggle === "0") {
    document.cookie = "djslots_overlay=0; path=/; max-age=0; SameSite=Lax";
    var oldRoot = document.getElementById("djslots-overlay-root");
    if (oldRoot) oldRoot.remove();
    return;
  }

  var active = toggle === "1" || document.cookie.indexOf("djslots_overlay=1") !== -1;
  if (!active) return;

  var OVERLAY_ID = "djslots-overlay-root";
  var POPOVER_ID = "djslots-popover";
  var CLIP_OVERFLOW_RE = /(auto|scroll|hidden|clip)/;

  var rootEl = null;
  var popoverEl = null;
  var entries = [];
  var activePopoverItem = null;
  var copyResetTimer = 0;
  var positionRaf = 0;
  var discoveryRaf = 0;

  function parseAttrs(text) {
    var attrs = {};
    var re = /(\w+)=("([^"]*)"|([^\s]+))/g;
    var m;
    while ((m = re.exec(text)) !== null) {
      attrs[m[1]] = m[3] !== undefined ? m[3] : m[4];
    }
    return attrs;
  }

  function collectSlots() {
    var walker = document.createTreeWalker(document.body, NodeFilter.SHOW_COMMENT, null);
    var stack = [];
    var slots = [];
    var node;
    while ((node = walker.nextNode())) {
      var val = (node.nodeValue || "").trim();
      if (val.indexOf("djslots:start ") === 0) {
        stack.push({ start: node, attrs: parseAttrs(val.slice(14)) });
      } else if (val === "djslots:end" && stack.length > 0) {
        var entry = stack.pop();
        entry.end = node;
        slots.push(entry);
      }
    }
    return slots;
  }

  function isElementVisible(el) {
    if (!el || !el.isConnected) return false;
    return el.getClientRects().length > 0;
  }

  function findPreviousVisibleSibling(node) {
    var prev = node.previousSibling;
    while (prev) {
      if (prev.nodeType === 1 && isElementVisible(prev)) {
        return prev;
      }
      prev = prev.previousSibling;
    }
    return null;
  }

  function computeSlotGeometry(startNode, endNode, slotName) {
    var parent = startNode.parentElement;
    if (!isElementVisible(parent)) {
      return null;
    }

    // Collect visible Element children between startNode and endNode
    var minLeft = Infinity;
    var minTop = Infinity;
    var maxRight = -Infinity;
    var maxBottom = -Infinity;
    var hasVisibleChild = false;

    var cur = startNode.nextSibling;
    while (cur && cur !== endNode) {
      if (cur.nodeType === 1 && isElementVisible(cur)) {
        var cr = cur.getBoundingClientRect();
        if (cr.width > 0 || cr.height > 0) {
          if (cr.left < minLeft) minLeft = cr.left;
          if (cr.top < minTop) minTop = cr.top;
          if (cr.right > maxRight) maxRight = cr.right;
          if (cr.bottom > maxBottom) maxBottom = cr.bottom;
          hasVisibleChild = true;
        }
      }
      cur = cur.nextSibling;
    }

    if (hasVisibleChild) {
      return {
        top: minTop,
        left: minLeft,
        width: Math.max(0, maxRight - minLeft),
        height: Math.max(0, maxBottom - minTop),
        empty: false,
        pillOnly: false,
      };
    }

    // Empty slot: check if parent explicitly opts into section-level highlighting
    var sectionAttr = parent.getAttribute("data-djslots-section");
    if (sectionAttr !== null && (sectionAttr === "" || sectionAttr === slotName)) {
      var sr = parent.getBoundingClientRect();
      return {
        top: sr.top,
        left: sr.left,
        width: sr.width,
        height: sr.height,
        empty: true,
        pillOnly: false,
      };
    }

    // Empty slot alongside siblings: anchor a compact insertion pill at the exact slot point
    var prevEl = findPreviousVisibleSibling(startNode);
    var parentRect = parent.getBoundingClientRect();
    var anchorLeft = parentRect.left;
    var anchorTop = parentRect.top;

    if (prevEl) {
      var pr = prevEl.getBoundingClientRect();
      var availRight = Math.min(parentRect.right, window.innerWidth - 8);
      if (pr.right + 60 <= availRight) {
        anchorLeft = pr.right + 6;
        anchorTop = pr.top + Math.max(0, (pr.height - 18) / 2);
      } else {
        // Block-level / full-width sibling: anchor below at parent left instead of overflowing right
        anchorLeft = Math.max(8, parentRect.left);
        anchorTop = pr.bottom + 4;
      }
    }

    return {
      top: anchorTop,
      left: anchorLeft,
      width: 0,
      height: 18,
      empty: true,
      pillOnly: true,
    };
  }

  function getAncestorClipRect(node) {
    var top = 0;
    var left = 0;
    var right = window.innerWidth;
    var bottom = window.innerHeight;
    var el = node ? node.parentElement : null;

    while (el && el !== document.body && el !== document.documentElement) {
      var style = window.getComputedStyle(el);
      if (
        CLIP_OVERFLOW_RE.test(style.overflow) ||
        CLIP_OVERFLOW_RE.test(style.overflowX) ||
        CLIP_OVERFLOW_RE.test(style.overflowY)
      ) {
        var cr = el.getBoundingClientRect();
        if (cr.top > top) top = cr.top;
        if (cr.left > left) left = cr.left;
        if (cr.right < right) right = cr.right;
        if (cr.bottom < bottom) bottom = cr.bottom;
      }
      el = el.parentElement;
    }

    return { top: top, left: left, right: right, bottom: bottom };
  }

  function ensureRoot() {
    if (rootEl && rootEl.parentNode === document.body) {
      return rootEl;
    }
    var existing = document.getElementById(OVERLAY_ID);
    if (existing) existing.remove();

    rootEl = document.createElement("div");
    rootEl.id = OVERLAY_ID;
    rootEl.style.cssText =
      "position:fixed;inset:0;pointer-events:none;z-index:2147483640;" +
      "font-family:ui-monospace,SFMono-Regular,Menlo,monospace;overflow:hidden;";
    document.body.appendChild(rootEl);
    return rootEl;
  }

  function ensurePopover(root) {
    if (popoverEl && popoverEl.parentNode === root) {
      return popoverEl;
    }
    popoverEl = document.createElement("div");
    popoverEl.id = POPOVER_ID;
    popoverEl.setAttribute("role", "tooltip");
    popoverEl.style.cssText =
      "position:fixed;top:0;left:0;display:none;pointer-events:none;z-index:2147483647;" +
      "background:#0f172a;color:#f8fafc;border:1px solid #334155;border-radius:6px;" +
      "padding:8px 10px;font-size:11px;line-height:1.45;max-width:340px;" +
      "box-shadow:0 10px 25px rgba(0,0,0,0.28);word-break:break-word;" +
      "font-family:ui-monospace,SFMono-Regular,Menlo,monospace;";
    root.appendChild(popoverEl);
    return popoverEl;
  }

  function hidePopover() {
    activePopoverItem = null;
    if (copyResetTimer) {
      window.clearTimeout(copyResetTimer);
      copyResetTimer = 0;
    }
    if (popoverEl) {
      popoverEl.style.display = "none";
    }
  }

  function renderPopoverContent(pop, item, copied) {
    pop.textContent = "";

    var titleEl = document.createElement("div");
    titleEl.style.cssText = "font-weight:700;color:#ffffff;";
    titleEl.textContent = item.slotName;
    pop.appendChild(titleEl);

    var metaEl = document.createElement("div");
    metaEl.style.cssText = "color:#cbd5e1;margin-top:2px;";
    metaEl.textContent = "v" + item.version + " · " + item.stability + " · " + item.mode;
    pop.appendChild(metaEl);

    if (item.replacement) {
      var replEl = document.createElement("div");
      replEl.style.cssText = "color:#fbbf24;margin-top:2px;";
      replEl.textContent = "Migrate to: " + item.replacement;
      pop.appendChild(replEl);
    }

    var statusEl = document.createElement("div");
    statusEl.style.cssText = "color:#94a3b8;margin-top:3px;";
    if (item.isEmpty) {
      var kind = item.hasRenderedContent ? "Empty (Placeholder)" : "Empty";
      statusEl.textContent = "0/" + item.registeredCount + " contributions · " + kind;
    } else {
      statusEl.textContent = item.visibleCount + "/" + item.registeredCount + " contributions";
    }
    pop.appendChild(statusEl);

    if (item.idsList.length > 0) {
      var idsEl = document.createElement("div");
      idsEl.style.cssText = "color:#38bdf8;margin-top:2px;";
      idsEl.textContent = "IDs: " + item.idsList.join(", ");
      pop.appendChild(idsEl);
    }

    var hintEl = document.createElement("div");
    hintEl.style.cssText =
      "margin-top:4px;font-size:10px;color:" + (copied ? "#4ade80" : "#cbd5e1") + ";";
    hintEl.textContent = copied ? "Copied!" : "Click label to copy slot name";
    pop.appendChild(hintEl);
  }

  function showPopover(item, copied) {
    if (!rootEl) return;
    var pop = ensurePopover(rootEl);
    activePopoverItem = item;
    renderPopoverContent(pop, item, !!copied);

    pop.style.maxWidth = Math.max(160, Math.min(340, window.innerWidth - 16)) + "px";
    pop.style.visibility = "hidden";
    pop.style.display = "block";

    var lr = item.label.getBoundingClientRect();
    var popW = pop.offsetWidth || 200;
    var popH = pop.offsetHeight || 60;
    var margin = 8;

    var left = Math.max(margin, Math.min(lr.left, window.innerWidth - popW - margin));
    var top = lr.bottom + 6;
    if (top + popH > window.innerHeight - margin) {
      top = lr.top - popH - 6;
    }
    top = Math.max(margin, Math.min(top, window.innerHeight - popH - margin));

    pop.style.left = left + "px";
    pop.style.top = top + "px";
    pop.style.visibility = "visible";
  }

  function copySlotName(item) {
    var done = function () {
      if (activePopoverItem === item) {
        showPopover(item, true);
        if (copyResetTimer) window.clearTimeout(copyResetTimer);
        copyResetTimer = window.setTimeout(function () {
          if (activePopoverItem === item) {
            showPopover(item, false);
          }
        }, 1200);
      }
    };
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(item.slotName).then(done, done);
    } else {
      done();
    }
  }

  function rebuildBoxes() {
    if (!document.body) return;
    hidePopover();
    var root = ensureRoot();
    root.textContent = "";
    popoverEl = null;
    entries = [];

    var slots = collectSlots();
    for (var i = 0; i < slots.length; i++) {
      var s = slots[i];
      var slotName = s.attrs.name || "";
      var visibleCount = s.attrs.visible || "0";
      var registeredCount = s.attrs.registered || "0";
      var isEmpty = s.attrs.empty === "1";
      var mode = s.attrs.mode || "item";
      var version = s.attrs.version || "1";
      var stability = s.attrs.stability || "stable";
      var replacement = s.attrs.replacement || "";
      var idsList = s.attrs.ids ? s.attrs.ids.split(",").filter(Boolean) : [];
      var counts = "(" + visibleCount + "/" + registeredCount + ")";
      var fullLabel = slotName + " " + counts;

      var box = document.createElement("div");
      box.style.cssText =
        "position:fixed;top:0;left:0;pointer-events:none;box-sizing:border-box;will-change:transform;";

      var label = document.createElement("div");
      label.textContent = fullLabel;
      label.title = fullLabel;
      label.tabIndex = 0;
      label.style.cssText =
        "position:absolute;left:-1px;color:#fff;font-size:10px;line-height:14px;" +
        "padding:1px 5px;white-space:nowrap;border-radius:2px;overflow:hidden;" +
        "text-overflow:ellipsis;box-shadow:0 1px 2px rgba(0,0,0,0.18);" +
        "pointer-events:auto;cursor:help;";

      var entry = {
        start: s.start,
        end: s.end,
        slotName: slotName,
        visibleCount: visibleCount,
        registeredCount: registeredCount,
        isEmpty: isEmpty,
        mode: mode,
        version: version,
        stability: stability,
        replacement: replacement,
        idsList: idsList,
        hasRenderedContent: false,
        counts: counts,
        fullLabel: fullLabel,
        box: box,
        label: label,
      };

      (function (item) {
        item.label.addEventListener("mouseenter", function () {
          showPopover(item, false);
        });
        item.label.addEventListener("focus", function () {
          showPopover(item, false);
        });
        item.label.addEventListener("mouseleave", function () {
          hidePopover();
        });
        item.label.addEventListener("blur", function () {
          hidePopover();
        });
        item.label.addEventListener("click", function (e) {
          e.preventDefault();
          e.stopPropagation();
          copySlotName(item);
        });
      })(entry);

      box.appendChild(label);
      root.appendChild(box);
      entries.push(entry);
    }

    ensurePopover(root);
    updatePositions();
  }

  function updatePositions() {
    positionRaf = 0;
    for (var i = 0; i < entries.length; i++) {
      var item = entries[i];
      if (!item.start.isConnected || !item.end.isConnected) {
        item.box.style.display = "none";
        continue;
      }

      var r = computeSlotGeometry(item.start, item.end, item.slotName);
      if (!r) {
        item.box.style.display = "none";
        continue;
      }

      var clip = getAncestorClipRect(item.start);
      var effWidth = r.pillOnly ? 1 : r.width;
      var boxRight = r.left + effWidth;
      var boxBottom = r.top + r.height;

      // Hide completely if scrolled outside ancestor container or viewport
      if (
        boxBottom <= clip.top ||
        r.top >= clip.bottom ||
        boxRight <= clip.left ||
        r.left >= clip.right
      ) {
        item.box.style.display = "none";
        continue;
      }

      var isSlotEmpty = r.empty || item.isEmpty;
      item.hasRenderedContent = !r.empty;
      var color = isSlotEmpty ? "#6366f1" : "#0ea5e9";
      var bg = isSlotEmpty ? "rgba(99,102,241,0.08)" : "rgba(14,165,233,0.05)";
      if (item.stability === "deprecated") {
        color = "#d97706";
        bg = "rgba(217,119,6,0.08)";
      } else if (item.stability === "experimental") {
        color = "#9333ea";
        bg = "rgba(147,51,234,0.08)";
      }
      item.box.style.display = "block";
      item.label.style.background = color;

      if (r.pillOnly) {
        // Compact insertion-point badge that never covers sibling UI or clips off right edge
        var maxPillW = Math.max(48, Math.min(110, clip.right - clip.left - 8));
        var pillX = Math.max(clip.left + 4, Math.min(r.left, clip.right - maxPillW - 4));
        item.box.style.border = "none";
        item.box.style.background = "transparent";
        item.box.style.width = "1px";
        item.box.style.height = "18px";
        item.box.style.clipPath = "none";
        item.box.style.transform = "translate3d(" + pillX + "px," + r.top + "px,0)";

        item.label.textContent = "+ " + item.fullLabel;
        item.label.style.top = "0";
        item.label.style.bottom = "auto";
        item.label.style.left = "0";
        item.label.style.right = "auto";
        item.label.style.maxWidth = maxPillW + "px";
        item.label.style.border = "1px dashed rgba(255,255,255,0.7)";
        continue;
      }

      var clipTop = Math.max(0, clip.top - r.top);
      var clipRight = Math.max(0, boxRight - clip.right);
      var clipBottom = Math.max(0, boxBottom - clip.bottom);
      var clipLeft = Math.max(0, clip.left - r.left);

      item.box.style.border = "1.5px dashed " + color;
      item.box.style.background = bg;
      item.box.style.width = r.width + "px";
      item.box.style.height = r.height + "px";
      item.box.style.transform = "translate3d(" + r.left + "px," + r.top + "px,0)";
      var topInset = clipTop > 0 ? clipTop : -24;
      item.box.style.clipPath =
        clipTop > 0 || clipRight > 0 || clipBottom > 0 || clipLeft > 0
          ? "inset(" +
            topInset +
            "px " +
            clipRight +
            "px " +
            clipBottom +
            "px " +
            clipLeft +
            "px)"
          : "none";

      // Place label ABOVE the box; if top-clipped, clamp inside top-left so it never covers sibling buttons below
      item.label.textContent = item.fullLabel;
      item.label.style.border = "none";
      var availW = Math.max(80, clip.right - r.left - 4);
      item.label.style.maxWidth = Math.min(Math.max(r.width, 120), availW) + "px";
      item.label.style.left = "0";
      item.label.style.right = "auto";
      if (r.top - 18 >= clip.top) {
        item.label.style.bottom = "calc(100% + 2px)";
        item.label.style.top = "auto";
      } else {
        item.label.style.top = Math.max(2, clipTop + 2) + "px";
        item.label.style.bottom = "auto";
      }
    }
  }

  function schedulePositionUpdate() {
    if (activePopoverItem) {
      hidePopover();
    }
    if (!positionRaf) {
      positionRaf = window.requestAnimationFrame(updatePositions);
    }
  }

  function scheduleDiscovery() {
    if (!discoveryRaf) {
      discoveryRaf = window.requestAnimationFrame(function () {
        discoveryRaf = 0;
        rebuildBoxes();
      });
    }
  }

  function init() {
    rebuildBoxes();

    document.addEventListener("scroll", schedulePositionUpdate, { capture: true, passive: true });
    document.addEventListener("scrollend", schedulePositionUpdate, { capture: true, passive: true });
    window.addEventListener("resize", schedulePositionUpdate, { passive: true });
    document.addEventListener("htmx:afterSwap", scheduleDiscovery);
    document.addEventListener("htmx:afterSettle", scheduleDiscovery);
    document.addEventListener("transitionend", schedulePositionUpdate, { passive: true });

    if (typeof ResizeObserver !== "undefined") {
      var ro = new ResizeObserver(schedulePositionUpdate);
      ro.observe(document.documentElement);
      if (document.body) ro.observe(document.body);
      var mainEl = document.querySelector("main");
      if (mainEl && mainEl !== document.body) ro.observe(mainEl);
    }

    if (typeof MutationObserver !== "undefined" && document.body) {
      var mo = new MutationObserver(function (mutations) {
        for (var i = 0; i < mutations.length; i++) {
          var target = mutations[i].target;
          if (target && (target.id === OVERLAY_ID || (rootEl && rootEl.contains(target)))) {
            continue;
          }
          scheduleDiscovery();
          return;
        }
      });
      mo.observe(document.body, {
        childList: true,
        subtree: true,
        attributes: true,
        attributeFilter: ["style", "class", "hidden"],
      });
    }
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
