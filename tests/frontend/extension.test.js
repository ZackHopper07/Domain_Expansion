// Tests for the Chrome extension's display logic (extension/lib/format.js) and settings helpers.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { cheapest, domainFromUrl, formatPrice, rankingField, sortOffers, statusInfo, timeAgo } from '../../extension/lib/format.js';
import { cleanUrl, comparisonUrl, originPattern } from '../../extension/lib/settings.js';

const offer = (registrar, registration_price, renewal_price, currency = 'USD') => ({ registrar, registration_price, renewal_price, currency });

test('ranks by first-year price when free, by renewal when taken', () => {
  assert.equal(rankingField({ status: 'available' }), 'registration_price');
  assert.equal(rankingField({ status: 'registered' }), 'renewal_price');
  assert.equal(rankingField({ status: 'unknown' }), 'renewal_price');
});

test('sorts cheapest first, missing prices last', () => {
  const offers = [offer('C', null, 9), offer('B', 2.79, 17.29), offer('A', 2.04, 14.21)];
  assert.deepEqual(sortOffers(offers, 'registration_price').map((o) => o.registrar), ['A', 'B', 'C']);
});

test('tags every registrar tied for cheapest', () => {
  const p = offer('Porkbun', 2.04, 14.21);
  const d = offer('Dynadot', 2.04, 14.45);
  const n = offer('NameSilo', 2.79, 17.29);
  assert.deepEqual([...cheapest([p, d, n], 'registration_price')], [p, d]);
});

test('no cheapest tag with one registrar, all-equal prices, or mixed currencies', () => {
  assert.equal(cheapest([offer('A', 5, 5)], 'registration_price').size, 0);
  assert.equal(cheapest([offer('A', 5, 5), offer('B', 5, 5)], 'registration_price').size, 0);
  assert.equal(cheapest([offer('A', 5, 5), offer('B', 1, 1, 'EUR')], 'registration_price').size, 0);
});

test('reads the domain from the current page address', () => {
  assert.equal(domainFromUrl('https://www.example.com/page?x=1'), 'example.com');
  assert.equal(domainFromUrl('https://docs.github.com/en'), 'docs.github.com');
  assert.equal(domainFromUrl('chrome://extensions'), null);
  assert.equal(domainFromUrl('http://localhost:5180/'), null);
  assert.equal(domainFromUrl('http://192.168.176.152/'), null);
  assert.equal(domainFromUrl('not a url'), null);
});

test('status labels and prices', () => {
  assert.equal(statusInfo('registered').label, 'Taken');
  assert.equal(statusInfo('something-new').label, 'Unknown');
  assert.equal(formatPrice(2060.25), '$2,060.25');
  assert.equal(formatPrice(null), null);
  assert.equal(timeAgo(new Date(Date.now() - 20 * 60000).toISOString()), '20 min ago');
});

test('settings: addresses are cleaned and validated', () => {
  assert.equal(cleanUrl(' http://192.168.176.152/ '), 'http://192.168.176.152');
  assert.equal(cleanUrl('http://localhost:8000'), 'http://localhost:8000');
  assert.throws(() => cleanUrl('ftp://example.com'));
  assert.throws(() => cleanUrl('not a url'));
  assert.equal(originPattern('http://192.168.176.152:8080/x'), 'http://192.168.176.152:8080/*');
  assert.equal(comparisonUrl('http://localhost:5180', ' my site.com '), 'http://localhost:5180/?q=my%20site.com');
});
