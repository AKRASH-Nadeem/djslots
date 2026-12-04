/* djslots DEBUG overlay: draws slot boundaries from HTML comment markers without layout impact. */
(function () {
  "use strict";

  var params = new URLSearchParams(window.location.search);
  var toggle = params.get("slots");
  if (toggle === "1") {
    document.cookie = "djslots_overlay=1; path=/; SameSite=Lax";
  } else if (toggle === "0") {
    document.cookie = "djslots_overlay=0; path=/; max-age=0; SameSite=Lax";
    return;
  }

  var active = toggle === "1" || document.cookie.indexOf("djslots_overlay=1") !== -1;
  if (!active) return;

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

  function renderOverlay() {
    var existing = document.getElementById("djslots-overlay-root");
    if (existing) existing.remove();

    var root = document.createElement("div");
    root.id = "djslots-overlay-root";
    root.style.cssText =
      "position:fixed;inset:0;pointer-events:none;z-index:2147483640;font-family:ui-monospace,SFMono-Regular,Menlo,monospace;";

    var slots = collectSlots();
    slots.forEach(function (s) {
      var r = computeRect(s.start, s.end);
      var box = document.createElement("div");
      var color = r.empty ? "#6366f1" : "#0ea5e9";
      box.style.cssText =
        "position:fixed;pointer-events:none;box-sizing:border-box;" +
        "border:1.5px dashed " + color + ";" +
        "background:" + (r.empty ? "rgba(99,102,241,0.08)" : "rgba(14,165,233,0.05)") + ";" +
        "top:" + r.top + "px;left:" + r.left + "px;" +
        "width:" + r.width + "px;height:" + r.height + "px;";

      var label = document.createElement("div");
      label.textContent =
        s.attrs.name + " (" + (s.attrs.visible || "0") + "/" + (s.attrs.registered || "0") + ")";
      label.style.cssText =
        "position:absolute;top:-1px;left:-1px;background:" + color + ";color:#fff;" +
        "font-size:10px;line-height:14px;padding:1px 5px;white-space:nowrap;border-radius:2px;";
      box.appendChild(label);
      root.appendChild(box);
    });

    document.body.appendChild(root);
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", renderOverlay);
  } else {
    renderOverlay();
  }
  window.addEventListener("resize", renderOverlay);
  window.addEventListener("scroll", renderOverlay, { passive: true });
  document.addEventListener("htmx:afterSwap", renderOverlay);
})();
