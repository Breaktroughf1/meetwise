// Two-step verification end to end (RR-5) against the local stack: enroll in Settings, sign in
// with a TOTP code, API refuses the password-only token, turn it off. TOTP codes are computed here
// with Node's crypto (RFC 6238), so no extra dependency. Usage: node e2e/mfa-flow.cjs
const { chromium } = require('playwright');
const { confirmSignup } = require('./mailpit.cjs');
const crypto = require('crypto');
const WEB = process.env.WEB || 'http://localhost:5173';

function totp(base32, offset = 0) {
  const alphabet = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ234567';
  let bits = '';
  for (const c of base32.replace(/=+$/, '').toUpperCase()) bits += alphabet.indexOf(c).toString(2).padStart(5, '0');
  const key = Buffer.from(bits.match(/.{8}/g).map((b) => parseInt(b, 2)));
  const counter = Buffer.alloc(8);
  counter.writeBigUInt64BE(BigInt(Math.floor(Date.now() / 30000) + offset));
  const h = crypto.createHmac('sha1', key).update(counter).digest();
  const o = h[h.length - 1] & 0xf;
  return String((h.readUInt32BE(o) & 0x7fffffff) % 1e6).padStart(6, '0');
}
const ok = (m) => console.log('PASS ' + m);

(async () => {
  const b = await chromium.launch();
  const p = await b.newPage({ ignoreHTTPSErrors: WEB.startsWith('https:') });
  const errors = []; p.on('console', (m) => { if (m.type() === 'error' && !/40[13]|Failed to load/.test(m.text())) errors.push(m.text()); });
  const email = `mfa-${Date.now()}@example.test`; const password = 'mfa-test-password-1';
  await p.goto(`${WEB}/register`);
  await p.getByLabel('Your name').fill('Mira Fernandes');
  await p.getByLabel('Email').fill(email);
  await p.getByLabel('Password', { exact: true }).fill(password);
  await p.getByLabel('Confirm password').fill(password);
  await p.getByLabel('I am 18 or older').check(); await p.getByRole('checkbox', { name: /Privacy Notice/ }).check();
  await p.getByRole('button', { name: 'Create account' }).click();
  await confirmSignup(p, email);
  await p.getByRole('heading', { name: 'Dashboard' }).waitFor();

  await p.goto(`${WEB}/settings`);
  await p.getByRole('button', { name: 'Set up two-step verification' }).click();
  await p.getByRole('img', { name: 'QR code for your authenticator app' }).waitFor();
  const secret = (await p.locator('code').first().textContent()).trim();
  await p.getByLabel('2. Enter the 6-digit code from the app').fill('000000');
  await p.getByRole('button', { name: 'Turn on' }).click();
  await p.getByText("That code didn't work.").waitFor(); ok('wrong enrollment code refused (E-AUTH-08)');
  await p.getByLabel('2. Enter the 6-digit code from the app').fill(totp(secret));
  await p.getByRole('button', { name: 'Turn on' }).click();
  await p.getByText(/Two-step verification is on/).waitFor(); ok('enrolled with QR/secret + TOTP code');

  await p.getByRole('button', { name: 'Sign out' }).click();
  await p.getByLabel('Email', { exact: true }).fill(email); await p.getByLabel('Password', { exact: true }).fill(password);
  await p.getByRole('button', { name: 'Sign in' }).click();
  await p.getByRole('heading', { name: 'Two-step verification' }).waitFor(); ok('password alone stops at the code step');

  // The API refuses the password-only (aal1) token too, not just the UI.
  const status = await p.evaluate(async () => {
    const key = Object.keys(sessionStorage).find((k) => k.endsWith('-auth-token'));
    const token = JSON.parse(sessionStorage.getItem(key)).access_token;
    const res = await fetch('/api/me', { headers: { Authorization: `Bearer ${token}` } });
    return `${res.status} ${(await res.json()).error?.code}`;
  });
  if (status !== '403 E-AUTH-05') throw new Error('API accepted an aal1 token: ' + status);
  ok('API rejects the aal1 token with 403 E-AUTH-05');

  await p.getByLabel('6-digit code').fill('123456'); await p.getByRole('button', { name: 'Verify' }).click();
  await p.getByText("That code didn't work.").waitFor(); ok('wrong sign-in code refused');
  await new Promise((r) => setTimeout(r, 31000 - (Date.now() % 30000))); // a fresh time step (codes are single-use)
  await p.getByLabel('6-digit code').fill(totp(secret)); await p.getByRole('button', { name: 'Verify' }).click();
  await p.getByRole('heading', { name: 'Dashboard' }).waitFor(); ok('correct code signs in (aal2)');

  await p.goto(`${WEB}/settings`);
  await p.getByRole('button', { name: 'Turn off two-step verification' }).click();
  await p.getByText('Two-step verification is off.').waitFor();
  await p.getByRole('button', { name: 'Sign out' }).click();
  await p.getByLabel('Email', { exact: true }).fill(email); await p.getByLabel('Password', { exact: true }).fill(password);
  await p.getByRole('button', { name: 'Sign in' }).click();
  await p.getByRole('heading', { name: 'Dashboard' }).waitFor(); ok('turned off: password alone signs in again');
  console.log(errors.length ? 'CONSOLE ERRORS:\n' + errors.join('\n') : 'no console errors');
  await b.close();
  if (errors.length) process.exit(1);
})().catch((e) => { console.error('FAIL', e.message); process.exit(1); });
