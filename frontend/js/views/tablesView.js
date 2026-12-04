import { api } from "../api.js";
import { escapeHtml, showToast, state } from "../state.js";

export function renderTablesView(container, refreshAll) {
  const fp = state.floorPlan || {
    total_tables: 0,
    total_capacity: 0,
    available_count: 0,
    occupied_count: 0,
    reserved_count: 0,
    cleaning_count: 0,
    tables: [],
  };

  container.innerHTML = `
    <div class="kpi-grid">
      <div class="kpi-card"><div class="kpi-label">Active Tables</div><div class="kpi-value">${fp.total_tables}</div></div>
      <div class="kpi-card"><div class="kpi-label">Total Seats</div><div class="kpi-value">${fp.total_capacity}</div></div>
      <div class="kpi-card"><div class="kpi-label">Available</div><div class="kpi-value" style="color:var(--success);">${fp.available_count}</div></div>
      <div class="kpi-card"><div class="kpi-label">Occupied</div><div class="kpi-value" style="color:var(--danger);">${fp.occupied_count}</div></div>
      <div class="kpi-card"><div class="kpi-label">Reserved</div><div class="kpi-value" style="color:var(--warning);">${fp.reserved_count}</div></div>
    </div>

    <div class="grid-2">
      <div class="card">
        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:12px;">
          <h3 style="margin:0;">Floor Plan</h3>
        </div>
        <div class="grid-cards" style="margin-bottom:16px;">
          ${
            fp.tables.length === 0
              ? `<div style="color:var(--text-muted);">No tables configured yet.</div>`
              : fp.tables
                  .map(
                    (tbl) => `
              <div class="menu-card">
                <div>
                  <div style="display:flex;justify-content:space-between;align-items:center;">
                    <strong>Table ${escapeHtml(tbl.table_number)}</strong>
                    <span class="badge ${tbl.status === "AVAILABLE" ? "badge-success" : tbl.status === "OCCUPIED" ? "badge-danger" : tbl.status === "RESERVED" ? "badge-warning" : "badge-info"}">${tbl.status}</span>
                  </div>
                  <div style="font-size:0.82rem;color:var(--text-muted);margin-top:4px;">
                    Section: ${escapeHtml(tbl.section)} · Seats: ${tbl.capacity}
                  </div>
                </div>
                <select data-tbl-status="${tbl.id}">
                  ${["AVAILABLE", "OCCUPIED", "RESERVED", "CLEANING"]
                    .map(
                      (s) => `<option value="${s}" ${tbl.status === s ? "selected" : ""}>${s}</option>`
                    )
                    .join("")}
                </select>
              </div>`
                  )
                  .join("")
          }
        </div>

        <form id="create-table-form" class="form-row" style="border-top:1px solid var(--border);padding-top:12px;">
          <input type="text" name="table_number" placeholder="Table # (e.g. T5)" required />
          <input type="text" name="section" placeholder="Section (MAIN/PATIO)" value="MAIN" required />
          <input type="number" name="capacity" min="1" value="4" required />
          <button type="submit" class="btn btn-primary">+ Add Table</button>
        </form>
      </div>

      <div class="card">
        <h3 style="margin-top:0;">Reservations</h3>
        <form id="create-resv-form" class="form-grid" style="margin-bottom:16px;">
          <div class="form-row">
            <input type="text" name="customer_name" placeholder="Guest Name" required />
            <input type="text" name="customer_phone" placeholder="Phone" required />
          </div>
          <div class="form-row">
            <input type="number" name="party_size" min="1" value="2" placeholder="Party Size" required />
            <input type="datetime-local" name="reserved_at" required />
          </div>
          <select name="table_id">
            <option value="">Assign Table (Optional)</option>
            ${fp.tables
              .map(
                (t) => `<option value="${t.id}">Table ${escapeHtml(t.table_number)} (${t.capacity}p · ${t.status})</option>`
              )
              .join("")}
          </select>
          <button type="submit" class="btn btn-primary">+ Book Reservation</button>
        </form>

        <div style="overflow-x:auto;">
          <table class="data-table">
            <thead><tr><th>Guest</th><th>Party</th><th>Time</th><th>Status</th><th>Action</th></tr></thead>
            <tbody>
              ${
                state.reservations.length === 0
                  ? `<tr><td colspan="5" style="color:var(--text-muted);">No reservations yet.</td></tr>`
                  : state.reservations
                      .map(
                        (r) => `
                  <tr>
                    <td>
                      <strong>${escapeHtml(r.customer_name)}</strong>
                      <div style="font-size:0.78rem;color:var(--text-muted);">${escapeHtml(r.customer_phone)}</div>
                    </td>
                    <td>${r.party_size}</td>
                    <td>${new Date(r.reserved_at).toLocaleString()}</td>
                    <td><span class="badge ${r.status === "SEATED" ? "badge-success" : r.status === "CANCELLED" ? "badge-danger" : "badge-info"}">${r.status}</span></td>
                    <td>
                      ${
                        ["PENDING", "CONFIRMED"].includes(r.status)
                          ? `<button class="btn btn-sm btn-success" data-seat-resv="${r.id}">Seat</button>`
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
      </div>
    </div>
  `;

  container.querySelectorAll("[data-tbl-status]").forEach((sel) => {
    sel.onchange = async () => {
      try {
        await api.request(`/api/v1/tables/${sel.dataset.tblStatus}/status`, {
          method: "PATCH",
          body: { status: sel.value },
        });
        showToast("Table status updated", "success");
        await refreshAll();
      } catch (err) {
        showToast(err.message, "error");
      }
    };
  });

  container.querySelector("#create-table-form").onsubmit = async (e) => {
    e.preventDefault();
    const fd = new FormData(e.target);
    try {
      await api.request("/api/v1/tables", {
        method: "POST",
        body: {
          table_number: fd.get("table_number"),
          section: fd.get("section"),
          capacity: Number(fd.get("capacity")),
        },
      });
      showToast("Table created", "success");
      await refreshAll();
    } catch (err) {
      showToast(err.message, "error");
    }
  };

  container.querySelector("#create-resv-form").onsubmit = async (e) => {
    e.preventDefault();
    const fd = new FormData(e.target);
    try {
      await api.request("/api/v1/reservations", {
        method: "POST",
        body: {
          customer_name: fd.get("customer_name"),
          customer_phone: fd.get("customer_phone"),
          party_size: Number(fd.get("party_size")),
          reserved_at: new Date(fd.get("reserved_at")).toISOString(),
          table_id: fd.get("table_id") || null,
        },
      });
      showToast("Reservation booked", "success");
      await refreshAll();
    } catch (err) {
      showToast(err.message, "error");
    }
  };

  container.querySelectorAll("[data-seat-resv]").forEach((btn) => {
    btn.onclick = async () => {
      const resv = state.reservations.find((r) => r.id === btn.dataset.seatResv);
      let tableId = resv?.table_id || null;
      if (!tableId) {
        const avail = fp.tables.find((t) => t.status === "AVAILABLE" && t.capacity >= (resv?.party_size || 1));
        tableId = avail?.id || null;
      }
      try {
        await api.request(`/api/v1/reservations/${btn.dataset.seatResv}/seat`, {
          method: "POST",
          body: { table_id: tableId },
        });
        showToast("Party seated!", "success");
        await refreshAll();
      } catch (err) {
        showToast(err.message, "error");
      }
    };
  });
}
