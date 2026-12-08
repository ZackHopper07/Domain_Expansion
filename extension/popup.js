import { cheapest, domainFromUrl, formatPrice, rankingField, sortOffers, statusInfo, timeAgo } from './lib/format.js';
import { comparisonUrl, hasApiAccess, loadSettings, requestApiAccess } from './lib/settings.js';

const $ = (id) => document.getElementById(id);
const inChrome = typeof chrome !== 'undefined' && !!chrome.tabs;

const els = {
  form: $('search'),
  query: $('query'),
  go: $('go'),
  thisSite: $('this-site'),
  output: $('output'),
  access: $('access'),
  accessOrigin: $('access-origin'),
  grant: $('grant'),
  tpl: $('result-tpl'),
};

let settings;

function openTab(url) {
  if (inChrome) chrome.tabs.create({ url });
  else window.open(url, '_blank', 'noopener');
}

function openSettings() {
  if (inChrome) chrome.runtime.openOptionsPage();
  else window.open('options.html', '_blank');
}

function showMessage(text, isError = false) {
  const box = document.createElement('p');
  box.className = `message-box${isError ? ' error' : ''}`;
  box.textContent = text;
  els.output.replaceChildren(box);
}

function setLoading(loading, domain) {
  els.go.disabled = loading;
  if (loading) {
    const box = document.createElement('p');
    box.className = 'message-box';
    const spin = document.createElement('span');
    spin.className = 'spinner';
    spin.setAttribute('aria-hidden', 'true');
    box.append(spin, `Checking ${domain}…`);
    els.output.replaceChildren(box);
  }
}

async function search(raw) {
  const query = raw.trim();
  if (!query) {
    showMessage('Type a domain name, like mybusiness.com.');
    els.query.focus();
    return;
  }

  setLoading(true, query);
  let response;
  try {
    response = await fetch(`${settings.apiUrl}/api/domains/search`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ domain: query }),
      signal: AbortSignal.timeout(20000),
    });
  } catch {
    setLoading(false);
    showMessage(`Couldn’t reach PriceMyDomain at ${settings.apiUrl}. Check that it’s running, or change the address in settings.`, true);
    return;
  }

  let body = null;
  try {
    body = await response.json();
  } catch {
    /* not JSON */
  }
  setLoading(false);

  if (!response.ok) {
    const detail = typeof body?.detail === 'string' ? body.detail : `The server returned an error (${response.status}).`;
    showMessage(detail, true);
    return;
  }
  render(body);
  try {
    await chrome.storage?.session?.set({ lastQuery: body.domain });
  } catch {
    /* session storage not available */
  }
}

function render(result) {
  const node = els.tpl.content.cloneNode(true);
  const status = statusInfo(result.status);

  const pill = node.querySelector('.pill');
  pill.textContent = status.label;
  pill.classList.add(status.tone);
  node.querySelector('.domain').textContent = result.domain;
  node.querySelector('.message').textContent = status.message(result.domain);

  if (result.status_note) {
    const note = node.querySelector('.note');
    note.textContent = result.status_note;
    note.hidden = false;
  }

  const field = rankingField(result);
  const best = cheapest(result.offers, field);
  const list = node.querySelector('.offers');
  for (const offer of sortOffers(result.offers, field)) {
    const item = document.createElement('li');
    const isBest = best.has(offer);
    item.className = `offer${isBest ? ' best' : ''}`;

    const name = document.createElement('span');
    name.className = 'offer-name';
    name.textContent = offer.registrar;
    if (isBest) {
      const tag = document.createElement('span');
      tag.className = 'tag';
      tag.textContent = 'Cheapest';
      name.append(tag);
    }

    const main = document.createElement('span');
    main.className = 'offer-main';
    const mainPrice = formatPrice(offer[field], offer.currency);
    main.textContent = mainPrice ? `${mainPrice}${field === 'registration_price' ? ' 1st yr' : ' /yr'}` : 'Not offered';

    const sub = document.createElement('span');
    sub.className = 'offer-sub';
    const parts = [];
    if (field === 'registration_price') parts.push(`Renews ${formatPrice(offer.renewal_price, offer.currency) ?? 'n/a'}`);
    parts.push(`transfer ${formatPrice(offer.transfer_price, offer.currency) ?? 'n/a'}`);
    if (offer.is_promotional) parts.push('intro price');
    const age = timeAgo(offer.updated_at);
    if (age) parts.push(`updated ${age}`);
    sub.textContent = parts.join(', ');

    item.append(name, main, sub);
    list.append(item);
  }
  if (!result.offers.length) list.hidden = true;

  if (result.errors?.length) {
    const errors = node.querySelector('.errors');
    errors.textContent = `No answer from ${result.errors.map((e) => e.registrar).join(', ')}, so their prices are missing.`;
    errors.hidden = false;
  }
  if (result.source === 'demo') node.querySelector('.sample').hidden = false;

  node.querySelector('.open-site').addEventListener('click', () => openTab(comparisonUrl(settings.siteUrl, result.domain)));
  els.output.replaceChildren(node);
}

async function offerThisSite() {
  if (!inChrome) return;
  try {
    const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
    const domain = domainFromUrl(tab?.url || '');
    if (!domain) return;
    els.thisSite.textContent = `Check this site: ${domain}`;
    els.thisSite.hidden = false;
    els.thisSite.addEventListener('click', () => {
      els.query.value = domain;
      search(domain);
    });
  } catch {
    /* no tab access */
  }
}

async function showAccessPanelIfNeeded() {
  if (await hasApiAccess(settings.apiUrl)) {
    els.access.hidden = true;
    return true;
  }
  els.accessOrigin.textContent = new URL(settings.apiUrl).origin;
  els.access.hidden = false;
  return false;
}

async function init() {
  settings = await loadSettings();

  $('settings').addEventListener('click', openSettings);
  $('access-settings').addEventListener('click', (e) => {
    e.preventDefault();
    openSettings();
  });
  els.grant.addEventListener('click', async () => {
    if (await requestApiAccess(settings.apiUrl)) els.access.hidden = true;
  });
  els.form.addEventListener('submit', async (e) => {
    e.preventDefault();
    if (!(await showAccessPanelIfNeeded())) return;
    search(els.query.value);
  });

  await showAccessPanelIfNeeded();
  await offerThisSite();

  try {
    const { lastQuery } = (await chrome.storage?.session?.get('lastQuery')) || {};
    if (lastQuery) els.query.value = lastQuery;
  } catch {
    /* session storage not available */
  }
  els.query.focus();
  els.query.select();
}

init();
