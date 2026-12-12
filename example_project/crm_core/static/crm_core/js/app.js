/* Custom Alpine.js components and HTMX lifecycle hooks for example_project. */

document.addEventListener("alpine:init", () => {
  Alpine.data("billingBreakdown", (domId) => ({
    open: true,
    items: [],
    total: "$0.00",
    init() {
      const el = document.getElementById(domId);
      if (el) {
        const data = JSON.parse(el.textContent);
        this.items = data.items || [];
        this.total = data.total || "$0.00";
      }
    },
    toggle() {
      this.open = !this.open;
    },
  }));
});

document.addEventListener("htmx:afterSettle", (evt) => {
  if (window.Alpine && evt.detail && evt.detail.target) {
    window.Alpine.initTree(evt.detail.target);
  }
});
