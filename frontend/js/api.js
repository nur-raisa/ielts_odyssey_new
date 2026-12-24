// Tiny fetch wrapper: adds the JWT, parses JSON, turns errors into readable messages.
(function () {
  const BASE = (window.APP_CONFIG && window.APP_CONFIG.API_BASE_URL) || "";
  const KEY = "ielts_odyssey_token";
  const store = {
    get() { try { return sessionStorage.getItem(KEY); } catch (e) { return null; } },
    set(t) { try { sessionStorage.setItem(KEY, t); } catch (e) {} },
    clear() { try { sessionStorage.removeItem(KEY); } catch (e) {} },
  };

  function message(detail) {
    if (!detail) return "Something went wrong. Please try again.";
    if (typeof detail === "string") return detail;
    if (Array.isArray(detail)) return detail.map(d => d.msg || JSON.stringify(d)).join("; ");
    return JSON.stringify(detail);
  }

  async function api(path, { method = "GET", body, auth = true } = {}) {
    const headers = {};
    if (body !== undefined) headers["Content-Type"] = "application/json";
    const token = store.get();
    if (auth && token) headers["Authorization"] = "Bearer " + token;
    let res;
    try {
      res = await fetch(BASE + path, { method, headers, body: body !== undefined ? JSON.stringify(body) : undefined });
    } catch (e) {
      throw new Error("Cannot reach the server. Check that the backend is running (" + (BASE || location.origin) + ").");
    }
    if (res.status === 204) return null;
    let data = null;
    try { data = await res.json(); } catch (e) {}
    if (!res.ok) {
      if (res.status === 401 && auth && token) {
        store.clear();
        window.dispatchEvent(new CustomEvent("auth-expired"));
      }
      throw new Error(message(data && data.detail));
    }
    return data;
  }

  window.api = api;
  window.tokenStore = store;
})();
