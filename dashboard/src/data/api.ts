export const DEFAULT_TIMEOUT_MS = 8000;
const AUTH_TOKEN_STORAGE_KEY = 'aas_auth_token';

const readAuthToken = (): string | null => {
  if (typeof window === 'undefined') return null;
  try {
    return window.localStorage.getItem(AUTH_TOKEN_STORAGE_KEY);
  } catch {
    return null;
  }
};

export const fetchWithTimeout = async (
  url: string,
  options: RequestInit = {},
  timeoutMs: number = DEFAULT_TIMEOUT_MS
): Promise<Response> => {
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), timeoutMs);
  try {
    const headers = new Headers(options.headers || {});
    const token = readAuthToken();
    if (token && !headers.has('X-AAS-Token')) {
      headers.set('X-AAS-Token', token);
    }
    return await fetch(url, { ...options, headers, signal: controller.signal });
  } finally {
    clearTimeout(timeout);
  }
};

export const fetchJson = async <T,>(
  url: string,
  timeoutMs: number = DEFAULT_TIMEOUT_MS
): Promise<T | null> => {
  try {
    const res = await fetchWithTimeout(url, {}, timeoutMs);
    if (!res.ok) return null;
    return await res.json();
  } catch {
    return null;
  }
};
