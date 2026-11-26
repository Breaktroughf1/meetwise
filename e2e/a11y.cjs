// Accessibility check in a real browser (M3 #48): axe-core on the main screens, including colour
// contrast (which jsdom cannot compute). Needs the local stack: ./meetwise up
// Usage: node e2e/a11y.cjs   (exits 1 on any violation)
const { chromium } = require('playwright');
const path = require('path');
const { confirmSignup } = require('./mailpit.cjs');

const BASE = 'http://localhost:5173';
const AXE = path.join(__dirname, '..', 'frontend', 'node_modules', 'axe-core', 'axe.min.js');
const TAGS = ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa'];
let failures = 0;

async function check(page, name) {
  // Measure the settled UI: a dialog mid-fade has partial opacity and fails contrast spuriously.
  await page.waitForFunction(() => document.getAnimations().every((a) => a.playState !== 'running'), null, { timeout: 5000 }).catch(() => {});
  await page.addScriptTag({ path: AXE });
  const violations = await page.evaluate(async (tags) => {
    const r = await window.axe.run(document, { runOnly: { type: 'tag', values: tags } });
    return r.violations.map((v) => `${v.id} (${v.impact}): ${v.nodes.map((n) => n.target.join(' ')).slice(0, 3).join(', ')}`);
  }, TAGS);
  if (violations.length) {
    failures += violations.length;
    console.log(`FAIL ${name}\n  ${violations.join('\n  ')}`);
  } else console.log(`PASS ${name}`);
}

(async () => {
  const browser = await chromium.launch();
  // bypassCSP: the app's Trusted Types CSP (correctly) blocks injecting axe; this is a test-only context.
  const page = await (await browser.newContext({ bypassCSP: true })).newPage();
  await page.goto(`${BASE}/login`);
  await page.getByRole('button', { name: /Sign in/ }).waitFor();
  await check(page, 'sign in');
  await page.goto(`${BASE}/register`);
  await page.getByRole('button', { name: /Create account/ }).waitFor();
  await check(page, 'register');

  const email = `a11y-${Date.now()}@example.test`;
  await page.getByLabel('Your name').fill('Axe Tester');
  await page.getByLabel('Email').fill(email);
  await page.getByLabel('Password', { exact: true }).fill('correct-horse-battery-a11y');
  await page.getByLabel('I am 18 or older').check();
  await page.getByRole('checkbox', { name: /Privacy Notice/ }).check();
  await page.getByRole('button', { name: /Create account/ }).click();
  await confirmSignup(page, email);
  await page.getByRole('heading', { name: 'Dashboard' }).waitFor();
  await check(page, 'dashboard');

  await page.goto(`${BASE}/meetings/new`);
  await page.getByRole('heading', { name: /New meeting/ }).waitFor();
  await check(page, 'new meeting');
  await page.getByLabel('Title').fill('Accessibility check');
  await page.getByRole('radio', { name: 'Paste text' }).check({ force: true });
  await page.getByLabel('Transcript text').fill(require('fs').readFileSync(path.join(__dirname, '..', 'backend/app/samples/sprint-planning.txt'), 'utf8'));
  await page.getByLabel(/Everyone in this recording knows/).check();
  await page.getByRole('button', { name: 'Upload and process' }).click();
  await page.getByRole('heading', { name: 'Action items' }).waitFor({ timeout: 30000 });
  await check(page, 'meeting notes');
  await page.getByRole('button', { name: 'Edit key points' }).click();
  await check(page, 'key points editor');
  await page.getByRole('button', { name: 'Done' }).click();
  const transcriptTab = page.getByRole('tab', { name: 'Transcript' });
  if (await transcriptTab.count()) await transcriptTab.click();
  await page.getByRole('list', { name: 'Transcript' }).waitFor();
  await check(page, 'transcript');
  const notesTab = page.getByRole('tab', { name: 'Notes' });
  if (await notesTab.count()) await notesTab.click();
  await page.getByRole('button', { name: /^.?\s*Export$/ }).click();
  await page.getByRole('dialog', { name: 'Export notes' }).waitFor();
  await check(page, 'export dialog');
  await page.keyboard.press('Escape');

  for (const [url, heading, name] of [
    ['/meetings', 'Meetings', 'meetings list'],
    ['/tasks', /^Tasks$/, 'tasks'],
    ['/templates', 'Meeting templates', 'templates'],
    ['/settings', 'Settings', 'settings'],
    ['/pricing', 'Plans and pricing', 'pricing'],
  ]) {
    await page.goto(BASE + url);
    await page.getByRole('heading', { name: heading, level: 1 }).waitFor();
    await check(page, name);
  }
  await browser.close();
  if (failures) {
    console.log(`${failures} accessibility violation(s)`);
    process.exit(1);
  }
  console.log('no accessibility violations');
})().catch((e) => {
  console.error('FAIL', e.message);
  process.exit(1);
});
