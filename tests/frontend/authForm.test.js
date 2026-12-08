// Tests for the sign-up / log-in form checks (src/utils/validateAuthForm.js).
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { getPasswordChecks, validateAuthForm } from '../../src/utils/validateAuthForm.js';

const GOOD = { name: 'Asha', email: 'asha@example.com', password: 'Strong#Pass1' };

test('accepts a complete sign-up', () => {
  assert.deepEqual(validateAuthForm('signup', GOOD), { valid: true, errors: {} });
});

test('sign-up needs a name, a valid email and a strong password', () => {
  const result = validateAuthForm('signup', { name: ' ', email: 'not-an-email', password: 'weak' });
  assert.equal(result.valid, false);
  assert.ok(result.errors.name);
  assert.ok(result.errors.email);
  assert.ok(result.errors.password);
});

test('password rules: length, uppercase and a special character', () => {
  const passed = (pw) => Object.fromEntries(getPasswordChecks(pw).map((c) => [c.id, c.passed]));
  assert.deepEqual(passed('short'), { length: false, uppercase: false, special: false });
  assert.deepEqual(passed('longenough'), { length: true, uppercase: false, special: false });
  assert.deepEqual(passed('Strong#Pass1'), { length: true, uppercase: true, special: true });
});

test('log-in only needs an email and some password', () => {
  assert.equal(validateAuthForm('signin', { email: 'asha@example.com', password: 'x' }).valid, true);
  const result = validateAuthForm('signin', { email: '', password: '' });
  assert.equal(result.valid, false);
  assert.ok(result.errors.email);
  assert.ok(result.errors.password);
});

test('confirm password must match when the form has it', () => {
  const result = validateAuthForm('signup', { ...GOOD, confirmPassword: 'Different#1' });
  assert.equal(result.valid, false);
  assert.ok(result.errors.confirmPassword);
});
