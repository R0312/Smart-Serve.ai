import { api } from "./api.js";
import { escapeHtml, showToast, state } from "./state.js";
import { renderAdminView } from "./views/adminView.js";
import { renderAiView } from "./views/aiView.js";
import { renderAuthView } from "./views/authView.js";
import { renderKdsView } from "./views/kdsView.js";
import { renderPosView } from "./views/posView.js";
import { renderTablesView } from "./views/tablesView.js";

const root = document.getElementById("app-root");
let activeWs = null;

api.onUnauthorized = () => {
  closeWs();
  render();
};

function closeWs() {
  if (activeWs) {
    activeWs.close();
    activeWs = null;
  }
  state.wsStatus = "disconnected";
}

function connectKdsWs() {
  closeWs();
  if (!api.auth.restaurantId || !api.auth.accessToken) return;
  activeWs = api.connectKdsWebSocket(
    api.auth.restaurantId,
    async (msg) => {
      if (msg.event === "kot.created" || msg.event === "kot.updated") {
        showToast(`Live KDS: ${msg.event} (${msg.data?.ticket_number || ""})`, "info");
        await refreshAll();
      }
    },
    (wsStatus) => {
      state.wsStatus = wsStatus;
      if (state.activeTab === "kds") {
        renderCurrentTab();
      }
    }
  );
}

async function bootstrapSession() {
  const [user, memberships] = await Promise.all([
    api.request("/api/v1/auth/me"),
    api.request("/api/v1/auth/memberships"),
  ]);
  api.setSessionData(user, memberships);
  connectKdsWs();
  await refreshAll();
}

async function refreshAll() {
  if (!api.auth.accessToken || !api.auth.restaurantId) {
    render();
    return;
  }

  const membership = (api.auth.memberships || []).find(
    (m) => m.restaurant_id === api.auth.restaurantId
  );
  const role = membership?.role || "STAFF";

  try {
    const [categories, menuItems, modifierGroups, tables, orders, kdsTickets, inventory] =
      await Promise.all([
        api.request("/api/v1/menu/categories"),
        api.request("/api/v1/menu/items"),
        api.request("/api/v1/menu/modifier-groups"),
        api.request("/api/v1/tables"),
        api.request("/api/v1/orders/?limit=50"),
        api.request("/api/v1/kds/tickets"),
        api.request("/api/v1/inventory/"),
      ]);

    state.categories = categories;
    state.menuItems = menuItems;
    state.modifierGroups = modifierGroups;
    state.tables = tables;
    state.orders = orders;
    state.kdsTickets = kdsTickets;
    state.inventory = inventory;

    if (!state.selectedTableId && tables.length > 0) {
      state.selectedTableId = tables[0].id;
    }

    if (["OWNER", "MANAGER", "STAFF"].includes(role)) {
      const [floorPlan, reservations] = await Promise.all([
        api.request("/api/v1/tables/floor-plan"),
        api.request("/api/v1/reservations"),
      ]);
      state.floorPlan = floorPlan;
      state.reservations = reservations;
    }

    if (["OWNER", "MANAGER", "KITCHEN"].includes(role)) {
      const [kdsMetrics, alerts] = await Promise.all([
        api.request("/api/v1/kds/metrics"),
        api.request("/api/v1/inventory/alerts"),
      ]);
      state.kdsMetrics = kdsMetrics;
      state.inventoryAlerts = alerts;
    }

    if (["OWNER", "MANAGER"].includes(role)) {
      const [staff, billingSummary] = await Promise.all([
        api.request("/api/v1/staff/"),
        api.request("/api/v1/billing/summary"),
      ]);
      state.staff = staff;
      state.billingSummary = billingSummary;
    } else {
      state.staff = [];
      state.billingSummary = null;
    }
  } catch (err) {
    showToast(`Sync error: ${err.message}`, "error");
  }

  render();
}

function renderCurrentTab() {
  const tabHost = document.getElementById("tab-content");
  if (!tabHost) return;
  if (state.activeTab === "pos") renderPosView(tabHost, refreshAll);
  else if (state.activeTab === "kds") renderKdsView(tabHost, refreshAll);
  else if (state.activeTab === "tables") renderTablesView(tabHost, refreshAll);
  else if (state.activeTab === "admin") renderAdminView(tabHost, refreshAll);
  else if (state.activeTab === "ai") renderAiView(tabHost, refreshAll);
}

function render() {
  if (!api.auth.accessToken) {
    renderAuthView(root, bootstrapSession);
    return;
  }

  const memberships = api.auth.memberships || [];
  const activeMembership = memberships.find((m) => m.restaurant_id === api.auth.restaurantId);
  const role = activeMembership?.role || "STAFF";

  root.innerHTML = `
    <div class="app-shell">
      <header class="topbar">
        <div class="topbar-left">
          <div style="display:flex;align-items:center;gap:10px;">
            <div class="brand-logo" style="width:34px;height:34px;font-size:14px;">SS</div>
            <strong>SmartServe AI</strong>
          </div>
          <nav class="nav-pills">
            <button class="nav-pill ${state.activeTab === "pos" ? "active" : ""}" data-tab="pos">POS Terminal</button>
            <button class="nav-pill ${state.activeTab === "kds" ? "active" : ""}" data-tab="kds">Kitchen (KDS)</button>
            <button class="nav-pill ${state.activeTab === "tables" ? "active" : ""}" data-tab="tables">Tables & Reservations</button>
            <button class="nav-pill ${state.activeTab === "admin" ? "active" : ""}" data-tab="admin">Menu / Stock / Staff</button>
            <button class="nav-pill ${state.activeTab === "ai" ? "active" : ""}" data-tab="ai">✨ AI Waiter & Insights</button>
          </nav>
        </div>

        <div class="topbar-right">
          <select id="restaurant-switcher" style="max-width:200px;">
            ${memberships
              .map(
                (m) => `<option value="${m.restaurant_id}" ${m.restaurant_id === api.auth.restaurantId ? "selected" : ""}>${escapeHtml(m.restaurant_name)} (${m.role})</option>`
              )
              .join("")}
          </select>
          <span class="badge badge-info">${escapeHtml(api.auth.user?.name || "")} · ${role}</span>
          <button class="btn btn-sm" id="btn-refresh">Refresh</button>
          <button class="btn btn-sm btn-danger" id="btn-logout">Logout</button>
        </div>
      </header>

      <main class="main-content" id="tab-content"></main>
    </div>
  `;

  root.querySelectorAll("[data-tab]").forEach((btn) => {
    btn.onclick = () => {
      state.activeTab = btn.dataset.tab;
      render();
    };
  });

  const switcher = root.querySelector("#restaurant-switcher");
  if (switcher) {
    switcher.onchange = async () => {
      api.setRestaurantId(switcher.value);
      state.activeOrderId = null;
      state.selectedTableId = null;
      connectKdsWs();
      await refreshAll();
    };
  }

  root.querySelector("#btn-refresh").onclick = refreshAll;
  root.querySelector("#btn-logout").onclick = async () => {
    try {
      if (api.auth.refreshToken) {
        await api.request("/api/v1/auth/logout", {
          method: "POST",
          body: { refresh_token: api.auth.refreshToken },
        });
      }
    } catch {
      // ignore logout error
    }
    closeWs();
    api.clearSession();
    render();
  };

  renderCurrentTab();
}

(async function init() {
  if (api.auth.accessToken) {
    try {
      await bootstrapSession();
      return;
    } catch {
      api.clearSession();
    }
  }
  render();
})();
