export const state = {
  activeTab: "pos",
  adminSubTab: "menu",
  categories: [],
  menuItems: [],
  modifierGroups: [],
  inventory: [],
  inventoryAlerts: [],
  tables: [],
  floorPlan: null,
  reservations: [],
  orders: [],
  activeOrderId: null,
  selectedTableId: null,
  selectedOrderType: "DINE_IN",
  selectedCategoryId: "ALL",
  menuSearch: "",
  kdsTickets: [],
  kdsMetrics: null,
  kdsStationFilter: "ALL",
  wsStatus: "disconnected",
  staff: [],
  billingSummary: null,
  aiChatMessages: [],
  aiUpsells: [],
  aiInsights: null,
  aiProfitPlan: null,
  aiTriage: null,
};

export function escapeHtml(str) {
  if (str === null || str === undefined) return "";
  return String(str)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

export function money(val) {
  const num = Number(val || 0);
  return `$${num.toFixed(2)}`;
}

export function showToast(message, type = "info") {
  const container = document.getElementById("toast-container");
  if (!container) return;
  const el = document.createElement("div");
  el.className = `toast ${type}`;
  el.textContent = message;
  container.appendChild(el);
  setTimeout(() => {
    el.remove();
  }, 3600);
}

export function openModal(title, bodyHtml, onMount) {
  const root = document.getElementById("modal-root");
  if (!root) return;
  root.innerHTML = `
    <div class="modal-backdrop" id="modal-backdrop">
      <div class="modal-card">
        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:14px;">
          <h3 style="margin:0;">${escapeHtml(title)}</h3>
          <button class="btn btn-sm" id="modal-close-btn">Close</button>
        </div>
        <div id="modal-body">${bodyHtml}</div>
      </div>
    </div>
  `;
  root.querySelector("#modal-close-btn").onclick = closeModal;
  root.querySelector("#modal-backdrop").onclick = (e) => {
    if (e.target.id === "modal-backdrop") closeModal();
  };
  if (onMount) onMount(root.querySelector("#modal-body"));
}

export function closeModal() {
  const root = document.getElementById("modal-root");
  if (root) root.innerHTML = "";
}
