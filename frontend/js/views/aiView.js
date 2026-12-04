import { api } from "../api.js";
import { escapeHtml, money, showToast, state } from "../state.js";

export function renderAiView(container, refreshAll) {
  const summary = state.billingSummary || {
    total_orders: 0,
    paid_orders: 0,
    gross_revenue: "0.00",
    total_tips: "0.00",
    average_ticket: "0.00",
  };

  container.innerHTML = `
    <div class="kpi-grid">
      <div class="kpi-card"><div class="kpi-label">Total Orders</div><div class="kpi-value">${summary.total_orders}</div></div>
      <div class="kpi-card"><div class="kpi-label">Paid Orders</div><div class="kpi-value">${summary.paid_orders}</div></div>
      <div class="kpi-card"><div class="kpi-label">Gross Revenue</div><div class="kpi-value" style="color:var(--success);">${money(summary.gross_revenue)}</div></div>
      <div class="kpi-card"><div class="kpi-label">Average Ticket</div><div class="kpi-value">${money(summary.average_ticket)}</div></div>
      <div class="kpi-card"><div class="kpi-label">Total Tips</div><div class="kpi-value">${money(summary.total_tips)}</div></div>
    </div>

    <div class="grid-2">
      <div class="card" style="grid-column:1/-1;">
        <div style="display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap;margin-bottom:12px;">
          <div><h3 style="margin:0;">🤝 Next-month profit improvement team</h3><div style="color:var(--text-muted);font-size:0.85rem;margin-top:4px;">Manager coordinates sales, inventory, marketing, and kitchen specialists. Proposed actions wait for owner approval.</div></div>
          <button class="btn btn-primary" id="btn-profit-plan">Build profit plan</button>
        </div>
        ${state.aiProfitPlan ? `
          <div style="display:grid;gap:12px;font-size:0.9rem;">
            <div><strong>Manager summary</strong><p style="margin:4px 0;color:var(--text-muted);">${escapeHtml(state.aiProfitPlan.executive_summary)}</p></div>
            <div class="grid-2">
              ${[["Sales & menu analytics", state.aiProfitPlan.sales_analysis], ["Inventory", state.aiProfitPlan.inventory_analysis], ["Marketing", state.aiProfitPlan.marketing_recommendations], ["Kitchen operations", state.aiProfitPlan.kitchen_recommendations]].map(([title, items]) => `<div><strong>${title}</strong><ul style="margin:4px 0 0 18px;">${(items || []).map(x => `<li>${escapeHtml(x)}</li>`).join("") || "<li>No recommendations returned.</li>"}</ul></div>`).join("")}
            </div>
            <div><strong>Actions requiring owner approval</strong><ul style="margin:4px 0 0 18px;">${(state.aiProfitPlan.actions_requiring_approval || []).map(x => `<li>${escapeHtml(x)}</li>`).join("") || "<li>No operational changes were proposed.</li>"}</ul></div>
            <details><summary>Baseline & assumptions</summary><p>Gross revenue ${money(state.aiProfitPlan.baseline?.gross_revenue)} · Paid orders ${state.aiProfitPlan.baseline?.paid_orders ?? 0} · Average ticket ${money(state.aiProfitPlan.baseline?.average_ticket)}</p><ul>${(state.aiProfitPlan.assumptions || []).map(x => `<li>${escapeHtml(x)}</li>`).join("")}</ul></details>
          </div>` : `<div style="color:var(--text-muted);font-size:0.9rem;">Build a coordinated plan from POS, menu, inventory, and kitchen data. Requires Gemini configuration.</div>`}
      </div>
      <!-- AI Waiter Chat -->
      <div class="card">
        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px;gap:8px;flex-wrap:wrap;">
          <h3 style="margin:0;">✨ Gemini AI Waiter & Order Agent</h3>
          <label style="display:flex;align-items:center;gap:6px;font-size:0.84rem;cursor:pointer;">
            <input type="checkbox" id="ai-auto-apply" checked style="width:auto;" />
            Auto-create/add to Draft Order
          </label>
        </div>

        <div class="chat-box" id="ai-chat-box">
          ${
            state.aiChatMessages.length === 0
              ? `<div style="color:var(--text-muted);font-size:0.88rem;">
                  Ask things like: <em>"Do you have anything vegan?"</em> or <em>"Order 2 Margherita Pizzas well done for Table A1"</em>.
                  (Requires <code>GEMINI_API_KEY</code> in <code>backend/.env</code>)
                </div>`
              : state.aiChatMessages
                  .map(
                    (m) => `
              <div class="chat-bubble ${m.role}">
                <div>${escapeHtml(m.content)}</div>
                ${
                  m.suggested_items?.length
                    ? `<div style="margin-top:6px;font-size:0.8rem;color:#fdba74;">
                        Suggested: ${m.suggested_items.map((i) => `${i.quantity}× ${escapeHtml(i.name)}`).join(", ")}
                      </div>`
                    : ""
                }
                ${
                  m.applied_order_id
                    ? `<div style="margin-top:4px;font-size:0.78rem;color:#86efac;">Applied to Order ID: ${escapeHtml(m.applied_order_id)}</div>`
                    : ""
                }
              </div>`
                  )
                  .join("")
          }
        </div>

        <form id="ai-chat-form" style="display:flex;gap:8px;">
          <input type="text" id="ai-chat-input" placeholder="Type guest request or dietary question..." required />
          <button type="submit" class="btn btn-primary">Send</button>
        </form>
      </div>

      <!-- Operational Insights -->
      <div class="card">
        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:12px;">
          <h3 style="margin:0;">📊 Gemini Operational Insights</h3>
          <button class="btn btn-primary btn-sm" id="btn-gen-insights">Generate Insights</button>
        </div>

        ${
          state.aiInsights
            ? `
          <div style="display:grid;gap:12px;font-size:0.9rem;">
            <div>
              <strong>Executive Summary</strong>
              <p style="margin:4px 0;color:var(--text-muted);">${escapeHtml(state.aiInsights.executive_summary)}</p>
            </div>
            <div>
              <strong>Top Opportunities</strong>
              <ul style="margin:4px 0 0 18px;">${(state.aiInsights.top_opportunities || []).map((x) => `<li>${escapeHtml(x)}</li>`).join("")}</ul>
            </div>
            <div>
              <strong>Inventory Actions</strong>
              <ul style="margin:4px 0 0 18px;">${(state.aiInsights.inventory_actions || []).map((x) => `<li>${escapeHtml(x)}</li>`).join("")}</ul>
            </div>
            <div>
              <strong>Kitchen Bottlenecks</strong>
              <ul style="margin:4px 0 0 18px;">${(state.aiInsights.kitchen_bottlenecks || []).map((x) => `<li>${escapeHtml(x)}</li>`).join("")}</ul>
            </div>
          </div>`
            : `<div style="color:var(--text-muted);font-size:0.9rem;">Click <strong>Generate Insights</strong> to analyze live revenue, top-selling dishes, KDS prep speed, and low-stock alerts with Gemini.</div>`
        }
      </div>
    </div>
  `;

  const chatBox = container.querySelector("#ai-chat-box");
  if (chatBox) chatBox.scrollTop = chatBox.scrollHeight;

  container.querySelector("#btn-profit-plan").onclick = async (event) => {
    const button = event.currentTarget;
    button.disabled = true;
    button.textContent = "Coordinating agents…";
    try {
      state.aiProfitPlan = await api.request("/api/v1/ai/profit-plan", {
        method: "POST", body: { objective: "Analyze my restaurant and help increase profit next month" },
      });
      renderAiView(container, refreshAll);
    } catch (err) {
      showToast(err.message, "error");
      button.disabled = false;
      button.textContent = "Build profit plan";
    }
  };

  container.querySelector("#ai-chat-form").onsubmit = async (e) => {
    e.preventDefault();
    const input = container.querySelector("#ai-chat-input");
    const msg = input.value.trim();
    if (!msg) return;
    const autoApply = container.querySelector("#ai-auto-apply").checked;

    const history = state.aiChatMessages.map((m) => ({ role: m.role, content: m.content }));
    state.aiChatMessages.push({ role: "user", content: msg });
    input.value = "";
    renderAiView(container, refreshAll);

    try {
      const res = await api.request("/api/v1/ai/waiter/chat", {
        method: "POST",
        body: {
          message: msg,
          table_id: state.selectedOrderType === "DINE_IN" ? state.selectedTableId : null,
          order_id: state.activeOrderId,
          conversation_history: history,
          auto_apply_to_order: autoApply,
        },
      });
      state.aiChatMessages.push({
        role: "model",
        content: res.reply,
        suggested_items: res.suggested_items,
        applied_order_id: res.applied_order_id,
      });
      if (res.applied_order_id) {
        state.activeOrderId = res.applied_order_id;
        showToast("AI Waiter updated Draft Order!", "success");
        await refreshAll();
      } else {
        renderAiView(container, refreshAll);
      }
    } catch (err) {
      state.aiChatMessages.push({ role: "model", content: `Error: ${err.message}` });
      showToast(err.message, "error");
      renderAiView(container, refreshAll);
    }
  };

  container.querySelector("#btn-gen-insights").onclick = async () => {
    try {
      state.aiInsights = await api.request("/api/v1/ai/insights");
      showToast("Gemini insights generated", "success");
      renderAiView(container, refreshAll);
    } catch (err) {
      showToast(err.message, "error");
    }
  };
}
