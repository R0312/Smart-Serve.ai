import { api } from "../api.js";
import { closeModal, escapeHtml, money, openModal, showToast, state } from "../state.js";

function tableBadgeClass(status) {
  if (status === "AVAILABLE") return "badge-success";
  if (status === "OCCUPIED") return "badge-danger";
  if (status === "RESERVED") return "badge-warning";
  return "badge-info";
}

function getActiveOrder() {
  return state.orders.find((o) => o.id === state.activeOrderId) || null;
}

export function renderPosView(container, refreshAll) {
  const activeOrder = getActiveOrder();
  const openOrders = state.orders.filter(
    (o) => !["COMPLETED", "CANCELLED"].includes(o.status)
  );

  const filteredItems = state.menuItems.filter((item) => {
    const matchesCat =
      state.selectedCategoryId === "ALL" || item.category_id === state.selectedCategoryId;
    const matchesSearch =
      !state.menuSearch ||
      item.name.toLowerCase().includes(state.menuSearch.toLowerCase()) ||
      (item.description || "").toLowerCase().includes(state.menuSearch.toLowerCase());
    return matchesCat && matchesSearch;
  });

  container.innerHTML = `
    <div class="grid-2">
      <!-- Left: Tables + Menu -->
      <div style="display:grid;gap:16px;">
        <div class="card">
          <div style="display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap;margin-bottom:10px;">
            <h3 style="margin:0;">Order Context</h3>
            <div class="chip-row">
              ${["DINE_IN", "TAKEAWAY", "DELIVERY"]
                .map(
                  (t) => `<button class="chip ${state.selectedOrderType === t ? "active" : ""}" data-order-type="${t}">${t.replace("_", " ")}</button>`
                )
                .join("")}
            </div>
          </div>

          ${
            state.selectedOrderType === "DINE_IN"
              ? `
            <div style="display:flex;gap:8px;overflow-x:auto;padding-bottom:4px;">
              ${
                state.tables.length === 0
                  ? `<div style="color:var(--text-muted);font-size:0.88rem;">No tables yet. Create tables in the Floor Plan tab.</div>`
                  : state.tables
                      .map(
                        (tbl) => `
                  <button class="table-tile ${state.selectedTableId === tbl.id ? "selected" : ""}" data-table-id="${tbl.id}">
                    <div style="font-weight:700;">${escapeHtml(tbl.table_number)}</div>
                    <div style="font-size:0.75rem;color:var(--text-muted);">${escapeHtml(tbl.section)} · ${tbl.capacity}p</div>
                    <span class="badge ${tableBadgeClass(tbl.status)}" style="margin-top:4px;">${tbl.status}</span>
                  </button>`
                      )
                      .join("")
              }
            </div>
          `
              : `<div style="color:var(--text-muted);font-size:0.86rem;">Order Type: <strong>${state.selectedOrderType}</strong> (no table required)</div>`
          }
        </div>

        <div class="card">
          <div style="display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap;margin-bottom:12px;">
            <h3 style="margin:0;">Menu</h3>
            <input type="search" id="menu-search-input" placeholder="Search dishes..." value="${escapeHtml(state.menuSearch)}" style="max-width:240px;" />
          </div>

          <div class="chip-row" style="margin-bottom:14px;">
            <button class="chip ${state.selectedCategoryId === "ALL" ? "active" : ""}" data-cat-id="ALL">All Items</button>
            ${state.categories
              .map(
                (c) => `<button class="chip ${state.selectedCategoryId === c.id ? "active" : ""}" data-cat-id="${c.id}">${escapeHtml(c.name)}</button>`
              )
              .join("")}
          </div>

          <div class="grid-cards">
            ${
              filteredItems.length === 0
                ? `<div style="color:var(--text-muted);">No menu items found. Add items in Admin -> Menu.</div>`
                : filteredItems
                    .map(
                      (item) => `
                <div class="menu-card ${item.is_available ? "" : "unavailable"}">
                  <div>
                    <div style="display:flex;justify-content:space-between;gap:8px;align-items:start;">
                      <strong>${escapeHtml(item.name)}</strong>
                      <span style="font-weight:700;color:#fdba74;">${money(item.price)}</span>
                    </div>
                    ${item.description ? `<div style="font-size:0.8rem;color:var(--text-muted);margin-top:4px;">${escapeHtml(item.description)}</div>` : ""}
                    <div class="chip-row" style="margin-top:8px;">
                      <span class="badge badge-muted">${escapeHtml(item.station)}</span>
                      ${item.is_vegetarian ? `<span class="badge badge-success">VEG</span>` : ""}
                      ${item.is_vegan ? `<span class="badge badge-success">VEGAN</span>` : ""}
                      ${item.is_gluten_free ? `<span class="badge badge-info">GF</span>` : ""}
                      ${!item.is_available ? `<span class="badge badge-danger">86 / OUT</span>` : ""}
                    </div>
                  </div>
                  <button class="btn btn-primary btn-sm" data-add-menu-item="${item.id}" ${item.is_available ? "" : "disabled"}>
                    + Add to Order
                  </button>
                </div>`
                    )
                    .join("")
            }
          </div>
        </div>
      </div>

      <!-- Right: Active Order & Billing Cart -->
      <div class="card cart-panel">
        <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;margin-bottom:12px;">
          <h3 style="margin:0;">Active Ticket</h3>
          <select id="open-order-select" style="max-width:220px;">
            <option value="">+ New Order</option>
            ${openOrders
              .map(
                (o) => `<option value="${o.id}" ${o.id === state.activeOrderId ? "selected" : ""}>${escapeHtml(o.order_number)} (${o.status} · ${money(o.total_amount)})</option>`
              )
              .join("")}
          </select>
        </div>

        ${
          activeOrder
            ? renderOrderCartBody(activeOrder)
            : `<div style="padding:26px 10px;text-align:center;color:var(--text-muted);border:1px dashed var(--border);border-radius:10px;">
                Select an open order or click <strong>+ Add to Order</strong> on any dish to start a new ticket.
              </div>`
        }
      </div>
    </div>
  `;

  // Wire order type chips
  container.querySelectorAll("[data-order-type]").forEach((btn) => {
    btn.onclick = () => {
      state.selectedOrderType = btn.dataset.orderType;
      renderPosView(container, refreshAll);
    };
  });

  // Wire table selection
  container.querySelectorAll("[data-table-id]").forEach((btn) => {
    btn.onclick = () => {
      state.selectedTableId = btn.dataset.tableId;
      const existing = openOrders.find((o) => o.table_id === state.selectedTableId);
      if (existing) state.activeOrderId = existing.id;
      renderPosView(container, refreshAll);
    };
  });

  // Wire search & categories
  const searchInput = container.querySelector("#menu-search-input");
  if (searchInput) {
    searchInput.oninput = (e) => {
      state.menuSearch = e.target.value;
      renderPosView(container, refreshAll);
      const nextInput = container.querySelector("#menu-search-input");
      if (nextInput) {
        nextInput.focus();
        nextInput.setSelectionRange(nextInput.value.length, nextInput.value.length);
      }
    };
  }
  container.querySelectorAll("[data-cat-id]").forEach((btn) => {
    btn.onclick = () => {
      state.selectedCategoryId = btn.dataset.catId;
      renderPosView(container, refreshAll);
    };
  });

  // Wire open order dropdown
  const orderSel = container.querySelector("#open-order-select");
  if (orderSel) {
    orderSel.onchange = () => {
      state.activeOrderId = orderSel.value || null;
      state.aiUpsells = [];
      renderPosView(container, refreshAll);
    };
  }

  // Wire Add Item buttons
  container.querySelectorAll("[data-add-menu-item]").forEach((btn) => {
    btn.onclick = async () => {
      const item = state.menuItems.find((m) => m.id === btn.dataset.addMenuItem);
      if (!item) return;
      if (item.modifier_groups && item.modifier_groups.length > 0) {
        openModifierModal(item, async (modifierOptionIds, notes, quantity) => {
          await addItemToActiveOrNewOrder(item.id, quantity, modifierOptionIds, notes, refreshAll);
        });
      } else {
        await addItemToActiveOrNewOrder(item.id, 1, [], null, refreshAll);
      }
    };
  });

  if (activeOrder) {
    wireActiveOrderActions(container, activeOrder, refreshAll);
  }
}

function renderOrderCartBody(order) {
  const pendingKotCount = order.items.filter(
    (i) => !i.kot_ticket_id && i.kot_status === "PENDING"
  ).length;

  return `
    <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;margin-bottom:8px;">
      <div>
        <strong>${escapeHtml(order.order_number)}</strong>
        <span class="badge badge-info">${order.status}</span>
        <span class="badge ${order.payment_status === "PAID" ? "badge-success" : "badge-warning"}">${order.payment_status}</span>
      </div>
      <span style="font-size:0.8rem;color:var(--text-muted);">${order.order_type}</span>
    </div>

    <div style="max-height:280px;overflow-y:auto;">
      ${order.items
        .map(
          (item) => `
        <div class="cart-item">
          <div>
            <div><strong>${escapeHtml(item.item_name_snapshot)}</strong> <span style="color:var(--text-muted);">× ${item.quantity}</span></div>
            ${
              item.modifiers_snapshot?.length
                ? `<div style="font-size:0.78rem;color:var(--text-muted);">${item.modifiers_snapshot.map((m) => escapeHtml(m.name)).join(", ")}</div>`
                : ""
            }
            <div style="font-size:0.74rem;color:var(--text-muted);">KOT: ${item.kot_status} · ${escapeHtml(item.station)}</div>
          </div>
          <div style="display:flex;align-items:center;gap:6px;">
            <strong>${money(item.line_total)}</strong>
            ${
              !item.kot_ticket_id
                ? `
              <button class="btn btn-sm" data-qty-minus="${item.id}" data-qty="${item.quantity}">-</button>
              <button class="btn btn-sm" data-qty-plus="${item.id}" data-qty="${item.quantity}">+</button>
            `
                : ""
            }
            ${
              item.kot_status !== "CANCELLED"
                ? `<button class="btn btn-sm btn-danger" data-remove-item="${item.id}">×</button>`
                : ""
            }
          </div>
        </div>`
        )
        .join("")}
    </div>

    <div class="totals-box">
      <div class="totals-row"><span>Subtotal</span><span>${money(order.subtotal)}</span></div>
      <div class="totals-row"><span>Discount</span><span>-${money(order.discount_amount)}</span></div>
      <div class="totals-row"><span>Tax</span><span>${money(order.tax_amount)}</span></div>
      <div class="totals-row"><span>Service Charge</span><span>${money(order.service_charge)}</span></div>
      <div class="totals-row grand"><span>Total</span><span>${money(order.total_amount)}</span></div>
    </div>

    <div style="display:grid;gap:8px;margin-top:14px;">
      ${
        pendingKotCount > 0
          ? `<button class="btn btn-primary" id="btn-confirm-kot">${order.status === "DRAFT" ? "Confirm & Fire KOT" : `Fire Addendum KOT (${pendingKotCount})`}</button>`
          : ""
      }
      <div class="form-row">
        <button class="btn" id="btn-quote-discount">Discount / Quote</button>
        <button class="btn btn-success" id="btn-pay-order">Pay / Split Bill</button>
      </div>
      <div class="form-row">
        <button class="btn" id="btn-view-invoice">View Invoice</button>
        <button class="btn" id="btn-ai-upsell">✨ AI Upsells</button>
      </div>
    </div>

    ${
      state.aiUpsells.length > 0
        ? `
      <div style="margin-top:12px;padding:10px;background:var(--bg);border:1px solid var(--border);border-radius:10px;">
        <div style="font-size:0.82rem;font-weight:700;color:#fdba74;margin-bottom:6px;">Gemini Upsell Suggestions</div>
        ${state.aiUpsells
          .map(
            (u) => `
          <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;padding:6px 0;border-top:1px solid var(--border);">
            <div style="font-size:0.82rem;">
              <strong>${escapeHtml(u.name)}</strong> (${money(u.price)})
              <div style="color:var(--text-muted);">${escapeHtml(u.pitch)}</div>
            </div>
            <button class="btn btn-sm btn-primary" data-add-upsell="${u.menu_item_id}">+ Add</button>
          </div>`
          )
          .join("")}
      </div>`
        : ""
    }
  `;
}

async function addItemToActiveOrNewOrder(
  menuItemId,
  quantity,
  modifierOptionIds,
  notes,
  refreshAll
) {
  try {
    const itemPayload = {
      menu_item_id: menuItemId,
      quantity,
      modifier_option_ids: modifierOptionIds,
      notes,
    };

    if (state.activeOrderId) {
      await api.request(`/api/v1/orders/${state.activeOrderId}/items`, {
        method: "POST",
        body: itemPayload,
      });
    } else {
      const created = await api.request("/api/v1/orders/", {
        method: "POST",
        body: {
          table_id: state.selectedOrderType === "DINE_IN" ? state.selectedTableId : null,
          order_type: state.selectedOrderType,
          items: [itemPayload],
        },
      });
      state.activeOrderId = created.id;
    }
    showToast("Item added to ticket", "success");
    await refreshAll();
  } catch (err) {
    showToast(err.message, "error");
  }
}

function wireActiveOrderActions(container, order, refreshAll) {
  container.querySelectorAll("[data-qty-minus]").forEach((btn) => {
    btn.onclick = async () => {
      const qty = Number(btn.dataset.qty) - 1;
      try {
        if (qty <= 0) {
          await api.request(`/api/v1/orders/${order.id}/items/${btn.dataset.qtyMinus}`, {
            method: "DELETE",
          });
        } else {
          await api.request(`/api/v1/orders/${order.id}/items/${btn.dataset.qtyMinus}`, {
            method: "PATCH",
            body: { quantity: qty },
          });
        }
        await refreshAll();
      } catch (err) {
        showToast(err.message, "error");
      }
    };
  });

  container.querySelectorAll("[data-qty-plus]").forEach((btn) => {
    btn.onclick = async () => {
      const qty = Number(btn.dataset.qty) + 1;
      try {
        await api.request(`/api/v1/orders/${order.id}/items/${btn.dataset.qtyPlus}`, {
          method: "PATCH",
          body: { quantity: qty },
        });
        await refreshAll();
      } catch (err) {
        showToast(err.message, "error");
      }
    };
  });

  container.querySelectorAll("[data-remove-item]").forEach((btn) => {
    btn.onclick = async () => {
      try {
        await api.request(`/api/v1/orders/${order.id}/items/${btn.dataset.removeItem}`, {
          method: "DELETE",
        });
        await refreshAll();
      } catch (err) {
        showToast(err.message, "error");
      }
    };
  });

  const confirmBtn = container.querySelector("#btn-confirm-kot");
  if (confirmBtn) {
    confirmBtn.onclick = async () => {
      try {
        const endpoint = order.status === "DRAFT" ? "confirm" : "fire-kot";
        await api.request(`/api/v1/orders/${order.id}/${endpoint}`, { method: "POST" });
        showToast("KOT fired to kitchen!", "success");
        await refreshAll();
      } catch (err) {
        showToast(err.message, "error");
      }
    };
  }

  const quoteBtn = container.querySelector("#btn-quote-discount");
  if (quoteBtn) {
    quoteBtn.onclick = () => openQuoteModal(order, refreshAll);
  }

  const payBtn = container.querySelector("#btn-pay-order");
  if (payBtn) {
    payBtn.onclick = () => openPaymentModal(order, refreshAll);
  }

  const invBtn = container.querySelector("#btn-view-invoice");
  if (invBtn) {
    invBtn.onclick = async () => {
      try {
        const inv = await api.request(`/api/v1/billing/orders/${order.id}/invoice`);
        openModal(
          `Invoice ${inv.invoice_number}`,
          `
            <div style="display:grid;gap:8px;font-size:0.9rem;">
              <div><strong>Issued:</strong> ${new Date(inv.issued_at).toLocaleString()}</div>
              <table class="data-table">
                <thead><tr><th>Item</th><th>Qty</th><th>Total</th></tr></thead>
                <tbody>
                  ${inv.line_items_snapshot
                    .map(
                      (li) => `<tr><td>${escapeHtml(li.item_name)}</td><td>${li.quantity}</td><td>${money(li.line_total)}</td></tr>`
                    )
                    .join("")}
                </tbody>
              </table>
              <div class="totals-box">
                <div class="totals-row"><span>Subtotal</span><span>${money(inv.subtotal)}</span></div>
                <div class="totals-row"><span>Discount</span><span>-${money(inv.discount_amount)}</span></div>
                <div class="totals-row"><span>Tax</span><span>${money(inv.tax_amount)}</span></div>
                <div class="totals-row"><span>Tips</span><span>${money(inv.tip_total)}</span></div>
                <div class="totals-row grand"><span>Total</span><span>${money(inv.total_amount)}</span></div>
                <div class="totals-row"><span>Amount Paid</span><span>${money(inv.amount_paid)}</span></div>
              </div>
            </div>
          `
        );
      } catch (err) {
        showToast(err.message, "error");
      }
    };
  }

  const upsellBtn = container.querySelector("#btn-ai-upsell");
  if (upsellBtn) {
    upsellBtn.onclick = async () => {
      try {
        const res = await api.request("/api/v1/ai/upsell", {
          method: "POST",
          body: { order_id: order.id, max_suggestions: 3 },
        });
        state.aiUpsells = res.recommendations || [];
        if (state.aiUpsells.length === 0) showToast("No upsell suggestions available", "info");
        renderPosView(container, refreshAll);
      } catch (err) {
        showToast(err.message, "error");
      }
    };
  }

  container.querySelectorAll("[data-add-upsell]").forEach((btn) => {
    btn.onclick = async () => {
      await addItemToActiveOrNewOrder(btn.dataset.addUpsell, 1, [], null, refreshAll);
    };
  });
}

function openModifierModal(item, onConfirm) {
  openModal(
    `Customize ${item.name}`,
    `
      <form id="mod-select-form" class="form-grid">
        ${item.modifier_groups
          .map(
            (g) => `
          <div style="border:1px solid var(--border);border-radius:8px;padding:10px;">
            <div style="font-weight:700;margin-bottom:6px;">
              ${escapeHtml(g.name)}
              ${g.is_required ? `<span class="badge badge-warning">Required</span>` : ""}
              <span style="font-size:0.78rem;color:var(--text-muted);">(min ${g.min_select}, max ${g.max_select})</span>
            </div>
            ${g.options
              .filter((o) => o.is_available)
              .map(
                (o) => `
              <label style="display:flex;align-items:center;gap:8px;padding:4px 0;cursor:pointer;">
                <input type="${g.max_select === 1 ? "radio" : "checkbox"}" name="grp_${g.id}" value="${o.id}" style="width:auto;" />
                <span>${escapeHtml(o.name)} (${Number(o.price_delta) >= 0 ? "+" : ""}${money(o.price_delta)})</span>
              </label>`
              )
              .join("")}
          </div>`
          )
          .join("")}
        <div class="form-row">
          <label class="field">Quantity<input type="number" name="quantity" min="1" value="1" /></label>
          <label class="field">Kitchen Notes<input type="text" name="notes" placeholder="e.g. No onions" /></label>
        </div>
        <button type="submit" class="btn btn-primary">Add to Ticket</button>
      </form>
    `,
    (body) => {
      body.querySelector("#mod-select-form").onsubmit = async (e) => {
        e.preventDefault();
        const selected = Array.from(
          body.querySelectorAll('input[type="radio"]:checked, input[type="checkbox"]:checked')
        ).map((el) => el.value);
        const qty = Number(body.querySelector('[name="quantity"]').value || 1);
        const notes = body.querySelector('[name="notes"]').value || null;
        closeModal();
        await onConfirm(selected, notes, qty);
      };
    }
  );
}

function openQuoteModal(order, refreshAll) {
  openModal(
    `Apply Discount / Tax Quote (${order.order_number})`,
    `
      <form id="quote-form" class="form-grid">
        <label class="field">Discount Percent (%)<input type="number" step="0.01" min="0" max="100" name="discount_percent" placeholder="e.g. 10" /></label>
        <label class="field">Or Flat Discount ($)<input type="number" step="0.01" min="0" name="discount_amount" placeholder="e.g. 5.00" /></label>
        <label class="field">Service Charge ($)<input type="number" step="0.01" min="0" name="service_charge" value="${order.service_charge}" /></label>
        <button type="submit" class="btn btn-primary">Update Bill Quote</button>
      </form>
    `,
    (body) => {
      body.querySelector("#quote-form").onsubmit = async (e) => {
        e.preventDefault();
        const fd = new FormData(e.target);
        const payload = { service_charge: fd.get("service_charge") || "0" };
        if (fd.get("discount_percent")) {
          payload.discount_percent = fd.get("discount_percent");
        } else if (fd.get("discount_amount")) {
          payload.discount_amount = fd.get("discount_amount");
        }
        try {
          await api.request(`/api/v1/billing/orders/${order.id}/quote`, {
            method: "POST",
            body: payload,
          });
          closeModal();
          showToast("Bill updated", "success");
          await refreshAll();
        } catch (err) {
          showToast(err.message, "error");
        }
      };
    }
  );
}

async function openPaymentModal(order, refreshAll) {
  let quote;
  try {
    quote = await api.request(`/api/v1/billing/orders/${order.id}/quote`, {
      method: "POST",
      body: {},
    });
  } catch (err) {
    showToast(err.message, "error");
    return;
  }

  openModal(
    `Settle Order ${order.order_number}`,
    `
      <div class="totals-box" style="margin-top:0;margin-bottom:14px;border-top:none;padding-top:0;">
        <div class="totals-row"><span>Order Total</span><span>${money(quote.total_amount)}</span></div>
        <div class="totals-row"><span>Already Paid</span><span>${money(quote.amount_paid)}</span></div>
        <div class="totals-row grand"><span>Balance Due</span><span>${money(quote.balance_due)}</span></div>
      </div>
      <form id="pay-form" class="form-grid">
        <div class="form-row">
          <label class="field">Amount ($)<input type="number" step="0.01" min="0.01" name="amount" value="${quote.balance_due}" required /></label>
          <label class="field">Tip ($)<input type="number" step="0.01" min="0" name="tip_amount" value="0.00" /></label>
        </div>
        <div class="form-row">
          <label class="field">
            Method
            <select name="method">
              <option value="CARD">CARD</option>
              <option value="CASH">CASH</option>
              <option value="UPI">UPI</option>
              <option value="WALLET">WALLET</option>
              <option value="OTHER">OTHER</option>
            </select>
          </label>
          <label class="field">Reference #<input type="text" name="reference_number" placeholder="Optional TXN ID" /></label>
        </div>
        <button type="submit" class="btn btn-success">Record Payment</button>
      </form>
    `,
    (body) => {
      body.querySelector("#pay-form").onsubmit = async (e) => {
        e.preventDefault();
        const fd = new FormData(e.target);
        try {
          const res = await api.request(`/api/v1/billing/orders/${order.id}/payments`, {
            method: "POST",
            body: {
              amount: fd.get("amount"),
              tip_amount: fd.get("tip_amount") || "0.00",
              method: fd.get("method"),
              reference_number: fd.get("reference_number") || null,
            },
          });
          closeModal();
          if (res.payment_status === "PAID") {
            state.activeOrderId = null;
            showToast("Order fully paid & settled!", "success");
          } else {
            showToast(`Partial payment recorded. Due: ${money(res.balance_due)}`, "info");
          }
          await refreshAll();
        } catch (err) {
          showToast(err.message, "error");
        }
      };
    }
  );
}
