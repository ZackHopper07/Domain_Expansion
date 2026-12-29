import * as mock from './mock';

// Set VITE_USE_MOCK=false and VITE_API_BASE_URL=http://localhost:8000 in
// frontend/.env once the FastAPI backend is running.
export const USE_MOCK = import.meta.env.VITE_USE_MOCK !== 'false';
const API_BASE = (import.meta.env.VITE_API_BASE_URL || '').replace(/\/$/, '');
const TIMEOUT_MS = 15000;

export function account(action, body = {}) {
  const api = new URL(API_BASE || '/', window.location.href);
  if (!window.isSecureContext || (api.protocol !== 'https:' && !['localhost', '127.0.0.1', '[::1]'].includes(api.hostname))) {
    return Promise.reject(new Error('Open PriceMyDomain over HTTPS to use your account.'));
  }
  return request('/api/auth/' + action, ['me', 'dashboard'].includes(action) ? { auth: true } : { method: 'POST', body, auth: true });
}

async function request(path, { method = 'GET', body, auth = false } = {}) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), TIMEOUT_MS);

  let response;
  try {
    response = await fetch(`${API_BASE}${path}`, {
      method,
      credentials: auth ? 'include' : 'same-origin',
      headers: body ? { 'Content-Type': 'application/json', ...(auth && { 'X-PMD-Auth': '1' }) } : undefined,
      body: body ? JSON.stringify(body) : undefined,
      signal: controller.signal,
    });
  } catch (err) {
    throw new Error(
      err.name === 'AbortError'
        ? 'The request took too long. Try again in a moment.'
        : 'We couldn’t reach the PriceMyDomain server. Check your connection and try again.',
    );
  } finally {
    clearTimeout(timer);
  }

  if (!response.ok) {
    if (auth && response.status === 429) throw new Error('Too many attempts. Wait a minute and try again.');
    let detail = '';
    try {
      detail = (await response.json()).detail;
    } catch {
      /* body wasn't JSON */
    }
    const error = new Error(typeof detail === 'string' && detail ? detail : `The server returned an error (${response.status}).`);
    error.status = response.status;
    throw error;
  }
  return response.json();
}

let healthPromise;

/** Whether the data is demo or live, and which registrars are connected. Fetched once per page load. */
export function getServiceInfo() {
  if (USE_MOCK) return Promise.resolve({ demo_mode: true, providers: mock.DEMO_REGISTRARS });
  healthPromise ??= request('/api/health').catch((err) => {
    healthPromise = undefined; // let a later call retry
    throw err;
  });
  return healthPromise;
}

export function searchDomain(domain) {
  if (USE_MOCK) return mock.searchDomain(domain);
  return request('/api/domains/search', { method: 'POST', body: { domain }, auth: window.isSecureContext });
}

export function getRecommendations(domain) {
  if (USE_MOCK) return mock.getRecommendations(domain);
  return request('/api/recommendations', { method: 'POST', body: { domain } });
}

export function getPriceHistory(domain) {
  if (USE_MOCK) return mock.getPriceHistory(domain);
  return request(`/api/price-history/${encodeURIComponent(domain)}`);
}
