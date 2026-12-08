import { DEFAULTS, loadSettings, requestApiAccess, saveSettings } from './lib/settings.js';

const form = document.getElementById('form');
const siteUrl = document.getElementById('siteUrl');
const apiUrl = document.getElementById('apiUrl');
const status = document.getElementById('status');

function say(text, kind = '') {
  status.textContent = text;
  status.className = `status-line ${kind}`;
}

async function test(settings) {
  try {
    const res = await fetch(`${settings.apiUrl}/api/health`, { signal: AbortSignal.timeout(10000) });
    const body = await res.json();
    if (!res.ok || body.status !== 'ok') {
      say(`Connected, but the API reports a problem (database: ${body.database ?? 'unknown'}).`, 'error');
      return;
    }
    const prices = body.demo_mode ? 'sample prices' : `prices from ${body.providers.join(', ')}`;
    say(`Connected. Availability from ${body.availability_source.toUpperCase()}, ${prices}.`, 'ok');
  } catch {
    say(`Couldn’t reach ${settings.apiUrl}. Check that PriceMyDomain is running there and the address is right.`, 'error');
  }
}

form.addEventListener('submit', async (e) => {
  e.preventDefault();
  let settings;
  try {
    settings = await saveSettings({ siteUrl: siteUrl.value, apiUrl: apiUrl.value });
  } catch (err) {
    say(err.message.startsWith('Use') ? err.message : 'Enter full addresses, like http://localhost:8000.', 'error');
    return;
  }
  siteUrl.value = settings.siteUrl;
  apiUrl.value = settings.apiUrl;

  // Chrome asks the user once per server before the extension may call it.
  if (!(await requestApiAccess(settings.apiUrl))) {
    say('Saved, but access to the API was not allowed, so the extension can’t check prices yet.', 'error');
    return;
  }
  say('Saved. Testing the connection…');
  await test(settings);
});

document.getElementById('reset').addEventListener('click', () => {
  siteUrl.value = DEFAULTS.siteUrl;
  apiUrl.value = DEFAULTS.apiUrl;
  say('Local defaults filled in. Press "Save and test".');
});

const current = await loadSettings();
siteUrl.value = current.siteUrl;
apiUrl.value = current.apiUrl;
