# PriceMyDomain Chrome extension

Check whether a domain is free and compare registrar prices without leaving the page you're on.

- **Toolbar popup:** type a domain and see availability and every registrar's price, cheapest first. "Check this site" fills in the domain of the page you're on.
- **Right-click:** select a name on any page (or right-click a link), then **Check "…" on PriceMyDomain** opens the full comparison.
- **Address bar:** type `pmd`, a space, then a domain (for example `pmd mybusiness.com`) and press Enter.

Plain JavaScript and CSS (Manifest V3), no build step. It uses the same PriceMyDomain API as the website, so API keys stay on the server.

## Install (Load unpacked)

The extension isn't on the Chrome Web Store, so it's installed from this folder:

1. Get the project files: clone the repository, or on GitHub click **Code → Download ZIP** and unzip it.
2. In Chrome, open **`chrome://extensions`**.
3. Turn on **Developer mode** (top right).
4. Click **Load unpacked** and choose this **`extension`** folder.
5. Click the puzzle icon in the toolbar and **pin** PriceMyDomain.

Works in other Chromium browsers (Edge, Brave) the same way.

## Point it at your PriceMyDomain server

Right-click the extension icon, then **Options** (or use the gear in the popup):

| Setup | Website address | API address |
|---|---|---|
| Local development (`npm run dev` + backend) | `http://localhost:5180` | `http://localhost:8000` |
| Server set up with [deploy/README.md](../deploy/README.md) | `http://<server address>` | the same address |

Press **Save and test**. The first time you use a new server address, Chrome asks to allow the extension to reach it; that's the only site access it requests. `localhost` is allowed from the start.

## Permissions

| Permission | Why |
|---|---|
| Access to your PriceMyDomain server (asked per address) | To call the API |
| `activeTab` | To offer "Check this site" for the page you're on, only when you open the popup |
| `contextMenus` | The right-click item |
| `storage` | To remember the server addresses |

It doesn't read page contents and sends nothing anywhere except your PriceMyDomain server.

## Files

| File | What it does |
|---|---|
| `manifest.json` | Extension definition (Manifest V3) |
| `popup.html`, `popup.js`, `popup.css` | The toolbar popup |
| `options.html`, `options.js` | Settings page |
| `background.js` | Right-click menu and `pmd` address-bar shortcut |
| `lib/format.js`, `lib/settings.js` | Shared helpers (tested in `tests/frontend/extension.test.js`) |
| `icons/` | Toolbar and store icons |

## Publishing to the Chrome Web Store (optional)

Requires a Chrome Web Store developer account (one-time $5 fee) and Google's review. Zip the contents of this folder and upload it in the developer dashboard. The public listing also needs a privacy policy, since the extension sends the domains you check to your PriceMyDomain server.
