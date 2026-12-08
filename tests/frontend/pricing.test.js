// Tests for the price comparison math the website shows (src/utils/pricing.js).
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { cheapestOffer, formatPrice, metricValue, sortOffers, timeAgo, totalCost } from '../../src/utils/pricing.js';

const offer = (registrar, registration, renewal, transfer, currency = 'USD') => ({
  registrar,
  registration_price: registration,
  renewal_price: renewal,
  transfer_price: transfer,
  currency,
});

// Real prices for a .xyz name on 2026-12-07
const PORKBUN = offer('Porkbun', 2.04, 14.21, 14.21);
const DYNADOT = offer('Dynadot', 2.54, 14.45, 14.45);
const NAMESILO = offer('NameSilo', 2.79, 17.29, 14.75);
const OFFERS = [NAMESILO, PORKBUN, DYNADOT];

test('formats US dollar prices', () => {
  assert.equal(formatPrice(11.81), '$11.81');
  assert.equal(formatPrice(2060.25), '$2,060.25');
  assert.equal(formatPrice(0), '$0.00');
  assert.equal(formatPrice(null), null);
});

test('total cost = first year + renewals for the remaining years', () => {
  assert.equal(totalCost(PORKBUN, 1), 2.04);
  assert.equal(Math.round(totalCost(PORKBUN, 3) * 100) / 100, 30.46); // 2.04 + 2 x 14.21
  assert.equal(totalCost(offer('X', null, 10, 10), 3), null); // no first-year price: no total
  assert.equal(totalCost(offer('X', 5, null, 10), 3), null); // no renewal price: no multi-year total
  assert.equal(totalCost(offer('X', 5, null, 10), 1), 5);
});

test('picks the value for each comparison column', () => {
  assert.equal(metricValue(NAMESILO, 'registration', 3), 2.79);
  assert.equal(metricValue(NAMESILO, 'renewal', 3), 17.29);
  assert.equal(metricValue(NAMESILO, 'transfer', 3), 14.75);
  assert.equal(metricValue(NAMESILO, 'unknown', 3), null);
});

test('finds the cheapest registrar for each column', () => {
  assert.equal(cheapestOffer(OFFERS, 'registration', 1).registrar, 'Porkbun');
  assert.equal(cheapestOffer(OFFERS, 'total', 3).registrar, 'Porkbun');
  assert.equal(cheapestOffer(OFFERS, 'transfer', 1).registrar, 'Porkbun');
  assert.equal(cheapestOffer([], 'registration', 1), null);
});

test('never compares prices in different currencies', () => {
  const euro = offer('EuroReg', 0.5, 0.5, 0.5, 'EUR');
  // Most offers are USD, so the cheap EUR offer is ignored rather than ranked against them.
  assert.equal(cheapestOffer([...OFFERS, euro], 'registration', 1).registrar, 'Porkbun');
});

test('sorts cheapest first and puts missing prices last', () => {
  const noTransfer = offer('NoTransfer', 1.0, 9.0, null);
  const sorted = sortOffers([noTransfer, ...OFFERS], 'transfer', 1).map((o) => o.registrar);
  assert.deepEqual(sorted, ['Porkbun', 'Dynadot', 'NameSilo', 'NoTransfer']);

  const desc = sortOffers(OFFERS, 'registration', 1, 'desc').map((o) => o.registrar);
  assert.deepEqual(desc, ['NameSilo', 'Dynadot', 'Porkbun']);
});

test('shows how fresh a price is in plain words', () => {
  const ago = (minutes) => new Date(Date.now() - minutes * 60000).toISOString();
  assert.equal(timeAgo(ago(0)), 'just now');
  assert.equal(timeAgo(ago(5)), '5 min ago');
  assert.equal(timeAgo(ago(180)), '3 hr ago');
  assert.equal(timeAgo(null), null);
  assert.equal(timeAgo('not a date'), null);
});
