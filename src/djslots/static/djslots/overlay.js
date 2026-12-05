/* djslots DEBUG overlay: production-grade viewport overlay with capture-phase scroll sync,
 * rAF coalescing, in-place transform updates, ancestor overflow clipping, and layout observers.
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
  var CLIP_OVERFLOW_RE = /(auto|scroll|hidden|clip)/;

  var rootEl = null;
  var entries = [];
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

  function computeRect(startNode, endNode) {
    var range = document.createRange();
    range.setStartAfter(startNode);
    range.setEndBefore(endNode);
    var rect = range.getBoundingClientRect();
    if (rect.width === 0 && rect.height === 0 && startNode.parentElement) {
      var parentRect = startNode.parentElement.getBoundingClientRect();
      return {
        top: parentRect.top,
        left: parentRect.left,
        width: Math.max(parentRect.width, 140),
        height: 22,
        empty: true,
      };
    }
    return {
      top: rect.top,
      left: rect.left,
      width: rect.width,
      height: rect.height,
      empty: false,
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

  function rebuildBoxes() {
    if (!document.body) return;
    var root = ensureRoot();
    root.textContent = "";
    entries = [];

    var slots = collectSlots();
    for (var i = 0; i < slots.length; i++) {
      var s = slots[i];
      var box = document.createElement("div");
      box.style.cssText =
        "position:fixed;top:0;left:0;pointer-events:none;box-sizing:border-box;will-change:transform;";

      var label = document.createElement("div");
      label.textContent =
        s.attrs.name + " (" + (s.attrs.visible || "0") + "/" + (s.attrs.registered || "0") + ")";
      label.style.cssText =
        "position:absolute;top:-1px;left:-1px;color:#fff;" +
        "font-size:10px;line-height:14px;padding:1px 5px;white-space:nowrap;border-radius:2px;";

      box.appendChild(label);
      root.appendChild(box);
      entries.push({ start: s.start, end: s.end, box: box, label: label });
    }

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

      var r = computeRect(item.start, item.end);
      if (r.width <= 0 && r.height <= 0) {
        item.box.style.display = "none";
        continue;
      }

      var clip = getAncestorClipRect(item.start);
      var boxRight = r.left + r.width;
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

      var color = r.empty ? "#6366f1" : "#0ea5e9";
      var bg = r.empty ? "rgba(99,102,241,0.08)" : "rgba(14,165,233,0.05)";

      var clipTop = Math.max(0, clip.top - r.top);
      var clipRight = Math.max(0, boxRight - clip.right);
      var clipBottom = Math.max(0, boxBottom - clip.bottom);
      var clipLeft = Math.max(0, clip.left - r.left);

      item.box.style.display = "block";
      item.box.style.border = "1.5px dashed " + color;
      item.box.style.background = bg;
      item.box.style.width = r.width + "px";
      item.box.style.height = r.height + "px";
      item.box.style.transform = "translate3d(" + r.left + "px," + r.top + "px,0)";
      item.box.style.clipPath =
        clipTop > 0 || clipRight > 0 || clipBottom > 0 || clipLeft > 0
          ? "inset(" +
            clipTop +
            "px " +
            clipRight +
            "px " +
            clipBottom +
            "px " +
            clipLeft +
            "px)"
          : "none";
      item.label.style.background = color;
    }
  }

  function schedulePositionUpdate() {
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

    // Capture-phase scroll catches ALL nested scroll containers (<main>, tables, modals)
    document.addEventListener("scroll", schedulePositionUpdate, { capture: true, passive: true });
    document.addEventListener("scrollend", schedulePositionUpdate, { capture: true, passive: true });
    window.addEventListener("resize", schedulePositionUpdate, { passive: true });
    document.addEventListener("htmx:afterSwap", scheduleDiscovery);

    if (typeof ResizeObserver !== "undefined") {
      var ro = new ResizeObserver(schedulePositionUpdate);
      ro.observe(document.documentElement);
      if (document.body) ro.observe(document.body);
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
