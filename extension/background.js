// Right-click menu and the "pmd" address-bar shortcut. Both open the full
// comparison on the PriceMyDomain website.
import { domainFromUrl } from './lib/format.js';
import { comparisonUrl, loadSettings } from './lib/settings.js';

const MENU_SELECTION = 'pmd-check-selection';
const MENU_LINK = 'pmd-check-link';

chrome.runtime.onInstalled.addListener(() => {
  chrome.contextMenus.create({
    id: MENU_SELECTION,
    title: 'Check “%s” on PriceMyDomain',
    contexts: ['selection'],
  });
  chrome.contextMenus.create({
    id: MENU_LINK,
    title: 'Check this link’s domain on PriceMyDomain',
    contexts: ['link'],
  });
});

async function openComparison(query, disposition = 'newForegroundTab') {
  const text = (query || '').trim().split(/\s+/)[0];
  if (!text) return;
  const { siteUrl } = await loadSettings();
  const url = comparisonUrl(siteUrl, text.slice(0, 253));
  if (disposition === 'currentTab') chrome.tabs.update({ url });
  else chrome.tabs.create({ url, active: disposition !== 'newBackgroundTab' });
}

chrome.contextMenus.onClicked.addListener((info) => {
  if (info.menuItemId === MENU_SELECTION) openComparison(info.selectionText);
  if (info.menuItemId === MENU_LINK) {
    const domain = domainFromUrl(info.linkUrl || '');
    if (domain) openComparison(domain);
  }
});

chrome.omnibox.setDefaultSuggestion({ description: 'Check a domain on PriceMyDomain, e.g. mybusiness.com' });
chrome.omnibox.onInputEntered.addListener((text, disposition) => openComparison(text, disposition));
