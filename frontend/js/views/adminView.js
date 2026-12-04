import { api } from "../api.js";
import { escapeHtml, money, showToast, state } from "../state.js";

export function renderAdminView(container, refreshAll) {
  container.innerHTML = `
    <div class="tabs-row" style="max-width:520px;">
      <button class="tab-btn ${state.adminSubTab === "menu" ? "active" : ""}" data-subtab="menu">Menu & Modifiers</button>
      <button class="tab-btn ${state.adminSubTab === "inventory" ? "active" : ""}" data-subtab="inventory">Inventory (${state.inventoryAlerts.length} Alerts)</button>
      <button class="tab-btn ${state.adminSubTab === "staff" ? "active" : ""}" data-subtab="staff">Staff & RBAC</button>
    </div>

    <div id="admin-sub-content"></div>
  `;

  container.querySelectorAll("[data-subtab]").forEach((btn) => {
    btn.onclick = () => {
      state.adminSubTab = btn.dataset.subtab;
      renderAdminView(container, refreshAll);
    };
  });

  const sub = container.querySelector("#admin-sub-content");
  if (state.adminSubTab === "menu") renderMenuAdmin(sub, refreshAll);
  else if (state.adminSubTab === "inventory") renderInventoryAdmin(sub, refreshAll);
  else renderStaffAdmin(sub, refreshAll);
}

function renderMenuAdmin(container, refreshAll) {
  container.innerHTML = `
    <div class="grid-2">
      <div class="card">
        <h3 style="margin-top:0;">Menu Items</h3>
        <table class="data-table">
          <thead><tr><th>Dish</th><th>Station</th><th>Price</th><th>Status</th><th>Action</th></tr></thead>
          <tbody>
            ${
              state.menuItems.length === 0
                ? `<tr><td colspan="5" style="color:var(--text-muted);">No menu items created yet.</td></tr>`
                : state.menuItems
                    .map(
                      (m) => `
                <tr>
                  <td><strong>${escapeHtml(m.name)}</strong></td>
                  <td><span class="badge badge-muted">${escapeHtml(m.station)}</span></td>
                  <td>${money(m.price)}</td>
                  <td><span class="badge ${m.is_available ? "badge-success" : "badge-danger"}">${m.is_available ? "Available" : "86'd"}</span></td>
                  <td>
                    <button class="btn btn-sm" data-toggle-avail="${m.id}" data-next="${!m.is_available}">
                      ${m.is_available ? "Mark 86" : "Restore"}
                    </button>
                  </td>
                </tr>`
                    )
                    .join("")
            }
          </tbody>
        </table>
      </div>

      <div style="display:grid;gap:16px;">
        <div class="card">
          <h3 style="margin-top:0;">Add Category</h3>
          <form id="add-cat-form" class="form-row">
            <input type="text" name="name" placeholder="Category (e.g. Mains, Drinks)" required />
            <button type="submit" class="btn btn-primary">+ Category</button>
          </form>
        </div>

        <div class="card">
          <h3 style="margin-top:0;">Add Menu Item</h3>
          <form id="add-item-form" class="form-grid">
            <div class="form-row">
              <input type="text" name="name" placeholder="Dish Name" required />
              <input type="number" step="0.01" min="0" name="price" placeholder="Price ($)" required />
            </div>
            <div class="form-row">
              <select name="category_id">
                <option value="">Uncategorized</option>
                ${state.categories.map((c) => `<option value="${c.id}">${escapeHtml(c.name)}</option>`).join("")}
              </select>
              <select name="station">
                <option value="MAIN">MAIN</option>
                <option value="GRILL">GRILL</option>
                <option value="OVEN">OVEN</option>
                <option value="BAR">BAR</option>
                <option value="DESSERT">DESSERT</option>
              </select>
            </div>
            <input type="text" name="description" placeholder="Short description" />
            <div class="chip-row">
              <label style="display:flex;align-items:center;gap:6px;"><input type="checkbox" name="is_vegetarian" style="width:auto;" /> Vegetarian</label>
              <label style="display:flex;align-items:center;gap:6px;"><input type="checkbox" name="is_vegan" style="width:auto;" /> Vegan</label>
              <label style="display:flex;align-items:center;gap:6px;"><input type="checkbox" name="is_gluten_free" style="width:auto;" /> Gluten Free</label>
            </div>
            <button type="submit" class="btn btn-primary">+ Add Menu Item</button>
          </form>
        </div>
      </div>
    </div>
  `;

  container.querySelectorAll("[data-toggle-avail]").forEach((btn) => {
    btn.onclick = async () => {
      try {
        await api.request(`/api/v1/menu/items/${btn.dataset.toggleAvail}/availability`, {
          method: "PATCH",
          body: { is_available: btn.dataset.next === "true" },
        });
        showToast("Availability updated", "success");
        await refreshAll();
      } catch (err) {
        showToast(err.message, "error");
      }
    };
  });

  container.querySelector("#add-cat-form").onsubmit = async (e) => {
    e.preventDefault();
    const fd = new FormData(e.target);
    try {
      await api.request("/api/v1/menu/categories", {
        method: "POST",
        body: { name: fd.get("name") },
      });
      showToast("Category added", "success");
      await refreshAll();
    } catch (err) {
      showToast(err.message, "error");
    }
  };

  container.querySelector("#add-item-form").onsubmit = async (e) => {
    e.preventDefault();
    const fd = new FormData(e.target);
    try {
      await api.request("/api/v1/menu/items", {
        method: "POST",
        body: {
          name: fd.get("name"),
          price: fd.get("price"),
          category_id: fd.get("category_id") || null,
          station: fd.get("station"),
          description: fd.get("description") || null,
          is_vegetarian: fd.get("is_vegetarian") === "on",
          is_vegan: fd.get("is_vegan") === "on",
          is_gluten_free: fd.get("is_gluten_free") === "on",
        },
      });
      showToast("Menu item added", "success");
      await refreshAll();
    } catch (err) {
      showToast(err.message, "error");
    }
  };
}

function renderInventoryAdmin(container, refreshAll) {
  container.innerHTML = `
    <div class="grid-2">
      <div class="card">
        <h3 style="margin-top:0;">Stock Levels</h3>
        <table class="data-table">
          <thead><tr><th>Item</th><th>On Hand</th><th>Reorder At</th><th>Status</th><th>Adjust</th></tr></thead>
          <tbody>
            ${
              state.inventory.length === 0
                ? `<tr><td colspan="5" style="color:var(--text-muted);">No inventory items yet.</td></tr>`
                : state.inventory
                    .map(
                      (inv) => `
                <tr>
                  <td><strong>${escapeHtml(inv.name)}</strong></td>
                  <td>${inv.quantity_on_hand} ${escapeHtml(inv.unit)}</td>
                  <td>${inv.reorder_threshold} ${escapeHtml(inv.unit)}</td>
                  <td><span class="badge ${inv.is_low_stock ? "badge-danger" : "badge-success"}">${inv.is_low_stock ? "LOW STOCK" : "OK"}</span></td>
                  <td>
                    <button class="btn btn-sm" data-inv-adj="${inv.id}" data-delta="-1">-1</button>
                    <button class="btn btn-sm" data-inv-adj="${inv.id}" data-delta="5">+5</button>
                  </td>
                </tr>`
                    )
                    .join("")
            }
          </tbody>
        </table>
      </div>

      <div class="card">
        <h3 style="margin-top:0;">Add Inventory Item</h3>
        <form id="add-inv-form" class="form-grid">
          <input type="text" name="name" placeholder="Ingredient / Stock Name" required />
          <select name="menu_item_id">
            <option value="">Standalone Ingredient (or link to Menu Item)</option>
            ${state.menuItems.map((m) => `<option value="${m.id}">Link to: ${escapeHtml(m.name)}</option>`).join("")}
          </select>
          <div class="form-row">
            <input type="number" step="0.1" min="0" name="quantity_on_hand" placeholder="Qty On Hand" value="20" required />
            <input type="number" step="0.1" min="0" name="reorder_threshold" placeholder="Alert Threshold" value="5" required />
            <input type="text" name="unit" placeholder="Unit" value="portions" required />
          </div>
          <button type="submit" class="btn btn-primary">+ Create Inventory Item</button>
        </form>
      </div>
    </div>
  `;

  container.querySelectorAll("[data-inv-adj]").forEach((btn) => {
    btn.onclick = async () => {
      try {
        await api.request(`/api/v1/inventory/${btn.dataset.invAdj}/adjust`, {
          method: "POST",
          body: { delta: btn.dataset.delta, reason: "Manual POS adjustment" },
        });
        showToast("Stock adjusted", "success");
        await refreshAll();
      } catch (err) {
        showToast(err.message, "error");
      }
    };
  });

  container.querySelector("#add-inv-form").onsubmit = async (e) => {
    e.preventDefault();
    const fd = new FormData(e.target);
    try {
      await api.request("/api/v1/inventory/", {
        method: "POST",
        body: {
          name: fd.get("name"),
          menu_item_id: fd.get("menu_item_id") || null,
          quantity_on_hand: fd.get("quantity_on_hand"),
          reorder_threshold: fd.get("reorder_threshold"),
          unit: fd.get("unit"),
        },
      });
      showToast("Inventory item added", "success");
      await refreshAll();
    } catch (err) {
      showToast(err.message, "error");
    }
  };
}

function renderStaffAdmin(container, refreshAll) {
  container.innerHTML = `
    <div class="grid-2">
      <div class="card">
        <h3 style="margin-top:0;">Team Members</h3>
        <table class="data-table">
          <thead><tr><th>Name</th><th>Email</th><th>Role</th><th>Status</th><th>Action</th></tr></thead>
          <tbody>
            ${
              state.staff.length === 0
                ? `<tr><td colspan="5" style="color:var(--text-muted);">Only OWNER/MANAGER can view or manage staff.</td></tr>`
                : state.staff
                    .map(
                      (s) => `
                <tr>
                  <td><strong>${escapeHtml(s.name)}</strong></td>
                  <td>${escapeHtml(s.email)}</td>
                  <td><span class="badge badge-info">${escapeHtml(s.role)}</span></td>
                  <td><span class="badge ${s.is_active ? "badge-success" : "badge-danger"}">${s.is_active ? "Active" : "Inactive"}</span></td>
                  <td>
                    ${
                      s.role !== "OWNER"
                        ? `<button class="btn btn-sm btn-danger" data-del-staff="${s.membership_id}">Remove</button>`
                        : "—"
                    }
                  </td>
                </tr>`
                    )
                    .join("")
            }
          </tbody>
        </table>
      </div>

      <div class="card">
        <h3 style="margin-top:0;">Add Staff Member</h3>
        <form id="add-staff-form" class="form-grid">
          <input type="text" name="name" placeholder="Full Name" required minlength="2" />
          <input type="email" name="email" placeholder="staff@restaurant.com" required />
          <input type="password" name="password" placeholder="Password (min 8 chars)" required minlength="8" />
          <select name="role">
            <option value="STAFF">STAFF (Waiter / Cashier)</option>
            <option value="KITCHEN">KITCHEN (Chef / KDS)</option>
            <option value="MANAGER">MANAGER</option>
          </select>
          <button type="submit" class="btn btn-primary">+ Add Staff</button>
        </form>
      </div>
    </div>
  `;

  container.querySelectorAll("[data-del-staff]").forEach((btn) => {
    btn.onclick = async () => {
      try {
        await api.request(`/api/v1/staff/${btn.dataset.delStaff}`, { method: "DELETE" });
        showToast("Staff removed", "success");
        await refreshAll();
      } catch (err) {
        showToast(err.message, "error");
      }
    };
  });

  container.querySelector("#add-staff-form").onsubmit = async (e) => {
    e.preventDefault();
    const fd = new FormData(e.target);
    try {
      await api.request("/api/v1/staff/", {
        method: "POST",
        body: {
          name: fd.get("name"),
          email: fd.get("email"),
          password: fd.get("password"),
          role: fd.get("role"),
        },
      });
      showToast("Staff member added", "success");
      await refreshAll();
    } catch (err) {
      showToast(err.message, "error");
    }
  };
}
