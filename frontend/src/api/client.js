const RAW_BASE = (import.meta.env.VITE_API_BASE_URL || '').trim().replace(/\/+$/, '');
const API_BASE = RAW_BASE ? `${RAW_BASE}/api` : '/api';

const ACCESS_KEY = 'nh_access_token';
const REFRESH_KEY = 'nh_refresh_token';

export function getAccessToken() {
  return localStorage.getItem(ACCESS_KEY) || '';
}

export function getRefreshToken() {
  return localStorage.getItem(REFRESH_KEY) || '';
}

export function setTokens(tokens) {
  if (tokens?.access) localStorage.setItem(ACCESS_KEY, tokens.access);
  if (tokens?.refresh) localStorage.setItem(REFRESH_KEY, tokens.refresh);
}

export function clearTokens() {
  localStorage.removeItem(ACCESS_KEY);
  localStorage.removeItem(REFRESH_KEY);
}

function formatError(data, status) {
  if (!data) return `Request failed (${status})`;
  if (typeof data === 'string') return data;
  if (data.detail) return data.detail;
  const parts = Object.entries(data).map(([key, value]) => {
    const msg = Array.isArray(value) ? value.join(', ') : String(value);
    return key === 'non_field_errors' ? msg : `${key}: ${msg}`;
  });
  return parts.join(' | ') || `Request failed (${status})`;
}

async function tryRefresh() {
  const refresh = getRefreshToken();
  if (!refresh) return false;
  const resp = await fetch(`${API_BASE}/auth/refresh/`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ refresh }),
  });
  if (!resp.ok) {
    clearTokens();
    return false;
  }
  const data = await resp.json();
  if (data.access) {
    setTokens({ access: data.access });
    return true;
  }
  return false;
}

export async function apiRequest(path, options = {}, retried = false) {
  const headers = {
    'Content-Type': 'application/json',
    ...(options.headers || {}),
  };
  const token = getAccessToken();
  if (token && !options.skipAuth) {
    headers.Authorization = `Bearer ${token}`;
  }

  const resp = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
    body: options.body && typeof options.body !== 'string' ? JSON.stringify(options.body) : options.body,
  });

  if (resp.status === 401 && !retried && !options.skipAuth && getRefreshToken()) {
    const refreshed = await tryRefresh();
    if (refreshed) {
      return apiRequest(path, options, true);
    }
  }

  if (resp.status === 204) {
    return null;
  }

  let data = null;
  const text = await resp.text();
  if (text) {
    try {
      data = JSON.parse(text);
    } catch {
      data = text;
    }
  }

  if (!resp.ok) {
    const err = new Error(formatError(data, resp.status));
    err.status = resp.status;
    err.data = data;
    throw err;
  }
  return data;
}
