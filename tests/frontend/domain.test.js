// Tests for the website's domain validation (src/utils/domain.js).
// Run with: npm test   (uses Node's built-in test runner, no extra tools)
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { parseDomain, withExtension } from '../../src/utils/domain.js';

test('cleans up what people type or paste', () => {
  const cases = {
    'mybusiness.com': 'mybusiness.com',
    '  MyBusiness.COM ': 'mybusiness.com',
    'https://www.mybusiness.io/about?x=1#top': 'mybusiness.io',
    'mybusiness.com.': 'mybusiness.com',
  };
  for (const [input, expected] of Object.entries(cases)) {
    const result = parseDomain(input);
    assert.equal(result.ok, true, input);
    assert.equal(result.domain, expected, input);
  }
});

test('adds .com when there is no extension, and says so', () => {
  const result = parseDomain('mybusiness');
  assert.equal(result.domain, 'mybusiness.com');
  assert.equal(result.tldAdded, true);
  assert.equal(parseDomain('mybusiness.io').tldAdded, false);
});

test('splits the name and the extension', () => {
  const result = parseDomain('coolbakery.io');
  assert.equal(result.name, 'coolbakery');
  assert.equal(result.tld, 'io');
});

test('rejects invalid names with a message a person can act on', () => {
  const invalid = ['', '   ', 'my business.com', '-bad.com', 'bad-.com', 'two..dots.com', 'café.com', 'name.c0m', `${'a'.repeat(64)}.com`];
  for (const input of invalid) {
    const result = parseDomain(input);
    assert.equal(result.ok, false, `should reject ${JSON.stringify(input)}`);
    assert.equal(typeof result.error, 'string');
    assert.ok(result.error.length > 10, `message for ${JSON.stringify(input)} is too short`);
  }
});

test('the space message suggests a fix', () => {
  assert.match(parseDomain('my business.com').error, /space/i);
});

test('swaps the extension on whatever was typed', () => {
  assert.equal(withExtension('coolbakery.com', 'io'), 'coolbakery.io');
  assert.equal(withExtension('coolbakery', 'app'), 'coolbakery.app');
  assert.equal(withExtension('', 'io'), '');
});
