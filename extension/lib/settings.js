// Where the PriceMyDomain website and API live. Saved in Chrome's sync storage.
//
// Local development: website http://localhost:5180, API http://localhost:8000.
// A server set up with deploy/README.md serves both from one address
// (for example http://192.168.176.152): use it for both.

export const DEFAULTS = {
  siteUrl: 'http://localhost:5180',
  apiUrl: 'http://localhost:8000',
};

const hasStorage = () => typeof chrome !== 'undefined' && chrome.storage?.sync;

export function cleanUrl(value) {
  const url = new URL(String(value).trim());
  if (url.protocol !== 'http:' && url.protocol !== 'https:') throw new Error('Use an address starting with http:// or https://');
  return url.origin + url.pathname.replace(/\/+$/, '');
}

export async function loadSettings() {
  if (!hasStorage()) return { ...DEFAULTS };
  const saved = await chrome.storage.sync.get(DEFAULTS);
  return { siteUrl: saved.siteUrl || DEFAULTS.siteUrl, apiUrl: saved.apiUrl || DEFAULTS.apiUrl };
}

export async function saveSettings(settings) {
  const clean = { siteUrl: cleanUrl(settings.siteUrl), apiUrl: cleanUrl(settings.apiUrl) };
  if (hasStorage()) await chrome.storage.sync.set(clean);
  return clean;
}

/** The permission pattern Chrome needs before the extension can call the API, e.g. "http://192.168.176.152/*". */
export function originPattern(url) {
  return `${new URL(url).origin}/*`;
}

export async function hasApiAccess(apiUrl) {
  if (typeof chrome === 'undefined' || !chrome.permissions) return true; // previewing outside Chrome
  return chrome.permissions.contains({ origins: [originPattern(apiUrl)] });
}

/** Must be called from a click: Chrome only shows the permission prompt in response to the user. */
export async function requestApiAccess(apiUrl) {
  if (typeof chrome === 'undefined' || !chrome.permissions) return true;
  return chrome.permissions.request({ origins: [originPattern(apiUrl)] });
}

export function comparisonUrl(siteUrl, query) {
  return `${siteUrl}/?q=${encodeURIComponent(query.trim())}`;
}
