import { api } from "../api.js";
import { showToast } from "../state.js";

export function renderAuthView(container, onAuthenticated) {
  let mode = "login";

  function draw() {
    container.innerHTML = `
      <div class="auth-shell">
        <div class="auth-card">
          <div class="brand-header">
            <div class="brand-logo">SS</div>
            <div>
              <h2 style="margin:0;">SmartServe AI</h2>
              <div style="color:var(--text-muted);font-size:0.86rem;">Agentic Restaurant POS Platform</div>
            </div>
          </div>

          <div class="tabs-row">
            <button class="tab-btn ${mode === "login" ? "active" : ""}" id="tab-login">Sign In</button>
            <button class="tab-btn ${mode === "register" ? "active" : ""}" id="tab-register">Register Restaurant</button>
          </div>

          ${
            mode === "login"
              ? `
            <form id="login-form" class="form-grid">
              <label class="field">
                Email
                <input type="email" name="email" placeholder="owner@restaurant.com" required />
              </label>
              <label class="field">
                Password
                <input type="password" name="password" placeholder="••••••••" required />
              </label>
              <button type="submit" class="btn btn-primary" style="margin-top:6px;">Sign In to POS</button>
            </form>
          `
              : `
            <form id="register-form" class="form-grid">
              <div class="form-row">
                <label class="field">
                  Owner Name
                  <input type="text" name="owner_name" required minlength="2" placeholder="Alice Sharma" />
                </label>
                <label class="field">
                  Owner Email
                  <input type="email" name="owner_email" required placeholder="alice@bistro.com" />
                </label>
              </div>
              <label class="field">
                Password (min 8 chars)
                <input type="password" name="password" required minlength="8" placeholder="StrongPassword123!" />
              </label>
              <div class="form-row">
                <label class="field">
                  Restaurant Name
                  <input type="text" name="restaurant_name" required minlength="2" placeholder="Bistro One" />
                </label>
                <label class="field">
                  Restaurant Email
                  <input type="email" name="restaurant_email" required placeholder="hello@bistro.com" />
                </label>
              </div>
              <div class="form-row">
                <label class="field">
                  Phone
                  <input type="text" name="phone" required minlength="10" placeholder="9876543210" />
                </label>
                <label class="field">
                  Address
                  <input type="text" name="address" required minlength="5" placeholder="100 MG Road, Bangalore" />
                </label>
              </div>
              <button type="submit" class="btn btn-primary" style="margin-top:6px;">Create Restaurant & Owner Account</button>
            </form>
          `
          }
        </div>
      </div>
    `;

    container.querySelector("#tab-login").onclick = () => {
      mode = "login";
      draw();
    };
    container.querySelector("#tab-register").onclick = () => {
      mode = "register";
      draw();
    };

    const loginForm = container.querySelector("#login-form");
    if (loginForm) {
      loginForm.onsubmit = async (e) => {
        e.preventDefault();
        const fd = new FormData(loginForm);
        try {
          const tokens = await api.request("/api/v1/auth/login", {
            method: "POST",
            skipAuth: true,
            body: {
              email: fd.get("email"),
              password: fd.get("password"),
            },
          });
          api.setTokens(tokens.access_token, tokens.refresh_token);
          await onAuthenticated();
          showToast("Signed in successfully", "success");
        } catch (err) {
          showToast(err.message, "error");
        }
      };
    }

    const regForm = container.querySelector("#register-form");
    if (regForm) {
      regForm.onsubmit = async (e) => {
        e.preventDefault();
        const fd = new FormData(regForm);
        const email = fd.get("owner_email");
        const password = fd.get("password");
        try {
          await api.request("/api/v1/auth/register", {
            method: "POST",
            skipAuth: true,
            body: {
              owner_name: fd.get("owner_name"),
              owner_email: email,
              password,
              restaurant_name: fd.get("restaurant_name"),
              restaurant_email: fd.get("restaurant_email"),
              phone: fd.get("phone"),
              address: fd.get("address"),
            },
          });
          const tokens = await api.request("/api/v1/auth/login", {
            method: "POST",
            skipAuth: true,
            body: { email, password },
          });
          api.setTokens(tokens.access_token, tokens.refresh_token);
          await onAuthenticated();
          showToast("Restaurant created and signed in!", "success");
        } catch (err) {
          showToast(err.message, "error");
        }
      };
    }
  }

  draw();
}
