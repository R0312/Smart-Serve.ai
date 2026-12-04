const STORAGE_KEY = "smartserve_pos_auth_v1";

export function loadAuthStorage() {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    return raw ? JSON.parse(raw) : null;
  } catch {
    return null;
  }
}

export function saveAuthStorage(data) {
  if (!data) {
    localStorage.removeItem(STORAGE_KEY);
    return;
  }
  localStorage.setItem(STORAGE_KEY, JSON.stringify(data));
}

export class ApiClient {
  constructor() {
    this.auth = loadAuthStorage() || {
      accessToken: null,
      refreshToken: null,
      restaurantId: null,
      user: null,
      memberships: [],
    };
    this.onUnauthorized = null;
  }

  setTokens(accessToken, refreshToken) {
    this.auth.accessToken = accessToken;
    this.auth.refreshToken = refreshToken;
    saveAuthStorage(this.auth);
  }

  setRestaurantId(restaurantId) {
    this.auth.restaurantId = restaurantId;
    saveAuthStorage(this.auth);
  }

  setSessionData(user, memberships) {
    this.auth.user = user;
    this.auth.memberships = memberships;
    if (!this.auth.restaurantId && memberships.length > 0) {
      this.auth.restaurantId = memberships[0].restaurant_id;
    }
    saveAuthStorage(this.auth);
  }

  clearSession() {
    this.auth = {
      accessToken: null,
      refreshToken: null,
      restaurantId: null,
      user: null,
      memberships: [],
    };
    saveAuthStorage(null);
  }

  async request(path, { method = "GET", body = null, skipAuth = false, _retried = false } = {}) {
    const headers = { "Content-Type": "application/json" };
    if (!skipAuth && this.auth.accessToken) {
      headers["Authorization"] = `Bearer ${this.auth.accessToken}`;
    }
    if (!skipAuth && this.auth.restaurantId) {
      headers["X-Restaurant-ID"] = this.auth.restaurantId;
    }

    const res = await fetch(path, {
      method,
      headers,
      body: body !== null ? JSON.stringify(body) : undefined,
    });

    if (res.status === 401 && !skipAuth && !_retried && this.auth.refreshToken) {
      const refreshed = await this.tryRefresh();
      if (refreshed) {
        return this.request(path, { method, body, skipAuth, _retried: true });
      }
      this.clearSession();
      if (this.onUnauthorized) this.onUnauthorized();
    }

    const text = await res.text();
    let payload = null;
    try {
      payload = text ? JSON.parse(text) : null;
    } catch {
      payload = { detail: text };
    }

    if (!res.ok) {
      const detail = payload?.detail || payload?.message || `HTTP ${res.status}`;
      const err = new Error(typeof detail === "string" ? detail : JSON.stringify(detail));
      err.status = res.status;
      err.payload = payload;
      throw err;
    }

    return payload;
  }

  async tryRefresh() {
    try {
      const res = await fetch("/api/v1/auth/refresh", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ refresh_token: this.auth.refreshToken }),
      });
      if (!res.ok) return false;
      const tokens = await res.json();
      this.setTokens(tokens.access_token, tokens.refresh_token);
      return true;
    } catch {
      return false;
    }
  }

  connectKdsWebSocket(restaurantId, onMessage, onStatusChange) {
    if (!this.auth.accessToken || !restaurantId) return null;
    const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
    const url = `${proto}//${window.location.host}/ws/kds/${restaurantId}?token=${encodeURIComponent(this.auth.accessToken)}`;
    const ws = new WebSocket(url);

    ws.onopen = () => onStatusChange?.("connected");
    ws.onclose = () => onStatusChange?.("disconnected");
    ws.onerror = () => onStatusChange?.("error");
    ws.onmessage = (event) => {
      try {
        onMessage(JSON.parse(event.data));
      } catch {
        // ignore malformed frames
      }
    };
    return ws;
  }
}

export const api = new ApiClient();
