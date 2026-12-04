import { api } from "../api.js";
import { escapeHtml, showToast, state } from "../state.js";

function getOrderForTicket(ticket) {
  return state.orders.find((o) => o.id === ticket.order_id) || null;
}

export function renderKdsView(container, refreshAll) {
  const stations = ["ALL", ...new Set(state.kdsTickets.map((t) => t.station))];
  const visibleTickets = state.kdsTickets.filter(
    (t) => state.kdsStationFilter === "ALL" || t.station === state.kdsStationFilter
  );
  const metrics = state.kdsMetrics || {
    queued_count: 0,
    preparing_count: 0,
    ready_count: 0,
    avg_prep_minutes: null,
  };

  container.innerHTML = `
    <div class="kpi-grid">
      <div class="kpi-card"><div class="kpi-label">Queued KOTs</div><div class="kpi-value">${metrics.queued_count}</div></div>
      <div class="kpi-card"><div class="kpi-label">Preparing</div><div class="kpi-value">${metrics.preparing_count}</div></div>
      <div class="kpi-card"><div class="kpi-label">Ready for Pickup</div><div class="kpi-value">${metrics.ready_count}</div></div>
      <div class="kpi-card"><div class="kpi-label">Avg Prep Time</div><div class="kpi-value">${metrics.avg_prep_minutes ?? "—"} ${metrics.avg_prep_minutes !== null ? "min" : ""}</div></div>
    </div>

    <div class="card" style="margin-bottom:16px;display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap;">
      <div class="chip-row">
        ${stations
          .map(
            (st) => `<button class="chip ${state.kdsStationFilter === st ? "active" : ""}" data-kds-station="${escapeHtml(st)}">${escapeHtml(st)}</button>`
          )
          .join("")}
      </div>
      <div style="display:flex;gap:10px;align-items:center;">
        <span class="badge ${state.wsStatus === "connected" ? "badge-success" : "badge-warning"}">
          WS: ${state.wsStatus}
        </span>
        <button class="btn btn-primary btn-sm" id="btn-ai-triage">✨ AI Kitchen Triage</button>
      </div>
    </div>

    ${
      state.aiTriage
        ? `
      <div class="card" style="margin-bottom:16px;border-color:rgba(249,115,22,0.5);">
        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;">
          <strong>Gemini Kitchen Expediter Triage</strong>
          <button class="btn btn-sm" id="btn-close-triage">Dismiss</button>
        </div>
        <p style="margin:0 0 8px 0;">${escapeHtml(state.aiTriage.summary)}</p>
        ${
          state.aiTriage.batching_tips?.length
            ? `<ul style="margin:0 0 8px 18px;color:var(--text-muted);">${state.aiTriage.batching_tips.map((t) => `<li>${escapeHtml(t)}</li>`).join("")}</ul>`
            : ""
        }
        <div style="display:flex;gap:8px;flex-wrap:wrap;">
          ${(state.aiTriage.prioritized_tickets || [])
            .map(
              (pt) => `<span class="badge badge-info">#${pt.priority_rank} ${escapeHtml(pt.ticket_number)} (${escapeHtml(pt.action)})</span>`
            )
            .join("")}
        </div>
      </div>`
        : ""
    }

    <div class="kds-grid">
      ${
        visibleTickets.length === 0
          ? `<div class="card" style="color:var(--text-muted);">Kitchen queue is clear!</div>`
          : visibleTickets
              .map((ticket) => {
                const order = getOrderForTicket(ticket);
                const ticketItems = order
                  ? order.items.filter((i) => i.kot_ticket_id === ticket.id && i.kot_status !== "CANCELLED")
                  : [];
                const ageMins = Math.max(
                  0,
                  Math.round((Date.now() - new Date(ticket.created_at).getTime()) / 60000)
                );
                return `
            <div class="kds-ticket status-${ticket.status}">
              <div style="display:flex;justify-content:space-between;align-items:center;">
                <div>
                  <strong>${escapeHtml(ticket.ticket_number)}</strong>
                  <div style="font-size:0.8rem;color:var(--text-muted);">
                    ${order ? escapeHtml(order.order_number) : ""} · Station: ${escapeHtml(ticket.station)}
                  </div>
                </div>
                <span class="badge ${ticket.status === "READY" ? "badge-success" : ticket.status === "PREPARING" ? "badge-warning" : "badge-info"}">
                  ${ticket.status} (${ageMins}m)
                </span>
              </div>

              <div style="display:grid;gap:6px;border-top:1px solid var(--border);padding-top:8px;">
                ${
                  ticketItems.length
                    ? ticketItems
                        .map(
                          (it) => `
                    <div>
                      <strong>${it.quantity}× ${escapeHtml(it.item_name_snapshot)}</strong>
                      ${it.notes ? `<div style="font-size:0.78rem;color:#fde047;">Note: ${escapeHtml(it.notes)}</div>` : ""}
                    </div>`
                        )
                        .join("")
                    : `<div style="color:var(--text-muted);font-size:0.84rem;">See order details</div>`
                }
              </div>

              <div style="display:flex;gap:8px;flex-wrap:wrap;">
                ${
                  ticket.status === "QUEUED"
                    ? `<button class="btn btn-primary btn-sm" data-kot-id="${ticket.id}" data-kot-next="PREPARING">Start Prep</button>`
                    : ""
                }
                ${
                  ticket.status === "PREPARING" || ticket.status === "QUEUED"
                    ? `<button class="btn btn-success btn-sm" data-kot-id="${ticket.id}" data-kot-next="READY">Mark Ready</button>`
                    : ""
                }
                ${
                  ticket.status === "READY"
                    ? `<button class="btn btn-sm" data-kot-id="${ticket.id}" data-kot-next="BUMPED">Bump / Served</button>`
                    : ""
                }
              </div>
            </div>`;
              })
              .join("")
      }
    </div>
  `;

  container.querySelectorAll("[data-kds-station]").forEach((btn) => {
    btn.onclick = () => {
      state.kdsStationFilter = btn.dataset.kdsStation;
      renderKdsView(container, refreshAll);
    };
  });

  container.querySelectorAll("[data-kot-id]").forEach((btn) => {
    btn.onclick = async () => {
      try {
        await api.request(`/api/v1/kds/tickets/${btn.dataset.kotId}/status`, {
          method: "PATCH",
          body: { status: btn.dataset.kotNext },
        });
        showToast(`Ticket moved to ${btn.dataset.kotNext}`, "success");
        await refreshAll();
      } catch (err) {
        showToast(err.message, "error");
      }
    };
  });

  const triageBtn = container.querySelector("#btn-ai-triage");
  if (triageBtn) {
    triageBtn.onclick = async () => {
      try {
        state.aiTriage = await api.request("/api/v1/ai/kitchen-triage", { method: "POST" });
        renderKdsView(container, refreshAll);
      } catch (err) {
        showToast(err.message, "error");
      }
    };
  }

  const closeTriage = container.querySelector("#btn-close-triage");
  if (closeTriage) {
    closeTriage.onclick = () => {
      state.aiTriage = null;
      renderKdsView(container, refreshAll);
    };
  }
}
