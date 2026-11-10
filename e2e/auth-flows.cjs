// Password reset end to end (AUTH-03, T-05) against the local stack incl. Mailpit.
// Usage: node e2e/auth-flows.cjs
const { chromium } = require('playwright');
(async () => {
  const b = await chromium.launch(); const p = await b.newPage();
  const errors = []; p.on('console', m => { if (m.type() === 'error' && !/401|400|Failed to load/.test(m.text())) errors.push(m.text()); });
  const email = `reset-${Date.now()}@example.test`;
  await p.goto('http://localhost:5173/register');
  await p.getByLabel('Email').fill(email);
  await p.getByLabel('Password', { exact: true }).fill('old-password-123');
  await p.getByLabel('Confirm password').fill('old-password-123');
  await p.getByLabel('I am 18 or older').check(); await p.getByRole('checkbox', { name: /Privacy Notice/ }).check();
  await p.getByRole('button', { name: 'Create account' }).click();
  await p.getByRole('heading', { name: 'Dashboard' }).waitFor();
  await p.getByRole('button', { name: 'Sign out' }).click();
  await p.getByRole('link', { name: 'Forgot password?' }).click();
  await p.getByRole('heading', { name: 'Reset your password' }).waitFor();
  await p.getByLabel('Email').fill(email); await p.getByRole('button', { name: 'Send reset link' }).click();
  await p.getByText(/If an account exists/).waitFor(); console.log('PASS reset requested (neutral message)');
  let link;
  for (let i = 0; i < 20 && !link; i++) {
    const list = await (await fetch('http://127.0.0.1:54324/api/v1/messages')).json();
    const m = list.messages.find(x => x.To.some(t => t.Address === email) && /Reset/.test(x.Subject));
    if (m) { const msg = await (await fetch(`http://127.0.0.1:54324/api/v1/message/${m.ID}`)).json(); link = (msg.Text.match(/https?:\/\/\S+verify\S+/) || [])[0]; }
    else await new Promise(r => setTimeout(r, 500));
  }
  console.log('reset email received:', !!link, link ? 'type=recovery: ' + link.includes('type=recovery') : '');
  await p.goto(link.replace(/&amp;/g, '&'));
  await p.getByLabel('New password', { exact: true }).fill('brand-new-password-1'); await p.getByLabel('Confirm new password').fill('brand-new-password-1');
  await p.getByRole('button', { name: 'Change password' }).click();
  await p.getByText('Your password has been changed.').waitFor(); console.log('PASS new password set, all sessions signed out');
  await p.getByLabel('Email').fill(email); await p.getByLabel('Password').fill('old-password-123');
  await p.getByRole('button', { name: 'Sign in' }).click();
  await p.getByText('Email or password is incorrect.').waitFor(); console.log('PASS old password rejected');
  await p.getByLabel('Password').fill('brand-new-password-1'); await p.getByRole('button', { name: 'Sign in' }).click();
  await p.getByRole('heading', { name: 'Dashboard' }).waitFor(); console.log('PASS new password signs in');
  await p.goto(link.replace(/&amp;/g, '&'));
  await p.waitForTimeout(1500);
  console.log('reused link ->', decodeURIComponent(p.url().split('#')[1] || '').replace(/access_token=[^&]+/, 'access_token=…').slice(0, 120));
  console.log(errors.length ? 'CONSOLE ERRORS ' + errors.join(' | ') : 'no console errors');
  await b.close();
})().catch(e => { console.error('FAIL', e.message); process.exit(1); });
