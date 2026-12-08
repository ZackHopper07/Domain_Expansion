// Pure helpers for showing search results. No Chrome APIs, so they can be tested with Node.

const usd = new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD' });

export function formatPrice(amount, currency = 'USD') {
  if (amount == null) return null;
  if (currency === 'USD') return usd.format(amount);
  try {
    return new Intl.NumberFormat('en-US', { style: 'currency', currency }).format(amount);
  } catch {
    return `${amount.toFixed(2)} ${currency}`;
  }
}

export const STATUS = {
  available: { label: 'Available', tone: 'good', message: (d) => `${d} is free to register.` },
  registered: { label: 'Taken', tone: 'bad', message: (d) => `${d} is already registered.` },
  reserved: { label: 'Reserved', tone: 'warn', message: (d) => `${d} is reserved by the registry.` },
  unavailable: { label: 'Unavailable', tone: 'bad', message: (d) => `${d} can’t be registered right now.` },
  unknown: { label: 'Unknown', tone: 'neutral', message: (d) => `We couldn’t confirm whether ${d} is free.` },
};

export function statusInfo(status) {
  return STATUS[status] || STATUS.unknown;
}

/**
 * Which price to rank by: first year when the name can be registered,
 * otherwise renewal (useful if you already own it).
 */
export function rankingField(result) {
  return result.status === 'available' ? 'registration_price' : 'renewal_price';
}

/** Offers sorted cheapest first by the ranking field; offers without that price go last. */
export function sortOffers(offers, field) {
  return [...offers].sort((a, b) => {
    const va = a[field];
    const vb = b[field];
    if (va == null && vb == null) return a.registrar.localeCompare(b.registrar);
    if (va == null) return 1;
    if (vb == null) return -1;
    return va - vb;
  });
}

/**
 * The cheapest offers (all of them when several tie), but only when at least two
 * registrars have a price to compare in the same currency. Returns a Set.
 */
export function cheapest(offers, field) {
  const priced = offers.filter((o) => o[field] != null && o.currency === 'USD');
  if (priced.length < 2) return new Set();
  const lowest = Math.min(...priced.map((o) => o[field]));
  if (priced.every((o) => o[field] === lowest)) return new Set(); // all the same price: nothing to point out
  return new Set(priced.filter((o) => o[field] === lowest));
}

/** Turns a page address into a domain to search, e.g. "https://www.example.com/page" -> "example.com". */
export function domainFromUrl(url) {
  try {
    const { protocol, hostname } = new URL(url);
    if (protocol !== 'http:' && protocol !== 'https:') return null;
    if (!hostname.includes('.') || /^\d+(\.\d+){3}$/.test(hostname) || hostname === 'localhost') return null;
    return hostname.replace(/^www\./, '');
  } catch {
    return null;
  }
}

export function timeAgo(iso, now = Date.now()) {
  if (!iso) return null;
  const then = new Date(iso).getTime();
  if (Number.isNaN(then)) return null;
  const mins = Math.round((now - then) / 60000);
  if (mins < 1) return 'just now';
  if (mins < 60) return `${mins} min ago`;
  const hours = Math.round(mins / 60);
  if (hours < 24) return `${hours} hr ago`;
  return new Date(iso).toLocaleDateString('en-US', { month: 'short', day: 'numeric' });
}
