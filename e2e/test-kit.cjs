// Browser run of test-kit/TEST-PLAN.md suites the main flow does not cover: custom templates (B),
// video upload + media player (C), SRT, bad files in the UI (G1), exports to issue trackers and
// the follow-up email (E), share links, workspaces and Ask (F).
// Usage: node e2e/test-kit.cjs [repo-root]   (stack from ./meetwise up; fake or real providers)
const { chromium } = require('playwright');
const path = require('path');
const { confirmSignup } = require('./mailpit.cjs');

const ROOT = process.argv[2] || path.join(__dirname, '..');
const KIT = (f) => path.join(ROOT, 'test-kit', f);
const WEB = process.env.WEB || 'http://localhost:5173';
const errors = [];
const ok = (m) => console.log(`PASS ${m}`);

async function newUser(browser, label, name) {
  const ctx = await browser.newContext({ viewport: { width: 1280, height: 900 } });
  await ctx.grantPermissions(['clipboard-read', 'clipboard-write'], { origin: WEB });
  const p = await ctx.newPage();
  p.on('console', (m) => { if (m.type() === 'error' && !/status of 4\d\d/.test(m.text())) errors.push(`${label}: ${m.text()}`); });
  p.on('pageerror', (e) => errors.push(`${label} pageerror: ${e.message}`));
  const email = `kit-${label}-${Date.now()}@example.test`;
  await p.goto(`${WEB}/register`);
  await p.getByLabel('Your name').fill(name);
  await p.getByLabel('Email').fill(email);
  await p.getByLabel('Password', { exact: true }).fill('long-enough-pass-kit');
  await p.getByLabel('Confirm password').fill('long-enough-pass-kit');
  await p.getByLabel('I am 18 or older').check();
  await p.getByRole('checkbox', { name: /Privacy Notice/ }).check();
  await p.getByRole('button', { name: 'Create account' }).click();
  await confirmSignup(p, email);
  await p.getByRole('heading', { name: 'Dashboard' }).waitFor();
  return { ctx, p, email };
}

async function newMeeting(p, { title, kind, file, template, participants = ['Sarah', 'Jordan'] }) {
  await p.goto(`${WEB}/meetings/new`);
  await p.getByLabel('Title').fill(title);
  for (const n of participants) { await p.getByPlaceholder('Type a name and press Enter').fill(n); await p.keyboard.press('Enter'); }
  if (template) await p.getByLabel('Meeting template').selectOption({ label: template });
  await p.getByRole('radio', { name: kind }).check({ force: true });
  await p.locator('input[type=file]').setInputFiles(file);
}

async function submit(p) {
  await p.getByLabel(/Everyone in this recording knows/).check();
  await p.getByRole('button', { name: 'Upload and process' }).click();
}

(async () => {
  const browser = await chromium.launch();
  const A = await newUser(browser, 'alice', 'Sarah Chen');
  const p = A.p;

  // B: custom template, used for a meeting, shown on it and filterable.
  await p.goto(`${WEB}/templates`);
  await p.getByRole('button', { name: 'New template' }).click();
  const dlg = p.getByRole('dialog', { name: 'New meeting template' });
  await dlg.getByLabel(/Template name/).fill('Client onboarding');
  await dlg.getByLabel(/AI extraction focus instructions/).fill('Group key points under Scope, Timeline and Risks; list every customer commitment.');
  await dlg.getByRole('button', { name: 'Create template' }).click();
  await p.getByRole('heading', { name: 'Client onboarding' }).waitFor();
  ok('custom template created (Templates page)');

  // B3: SRT with the custom template.
  await newMeeting(p, { title: 'Acme Corp On-Premise Rollout', kind: 'Transcript file', file: KIT('08-client-onboarding.srt'), template: 'Client onboarding (Custom)', participants: ['Elena', 'Carlos'] });
  await p.getByText(/Selected:/).waitFor();
  await submit(p);
  await p.getByRole('heading', { name: 'Action items' }).waitFor({ timeout: 60000 });
  await p.getByText('Client onboarding', { exact: true }).first().waitFor();
  const srtUrl = p.url();
  ok('SRT upload with a custom template completes; template shown on the meeting');
  await p.goto(`${WEB}/meetings?template=client_onboarding`);
  await p.getByRole('link', { name: 'Acme Corp On-Premise Rollout' }).waitFor();
  ok('meetings list filters by the custom template');

  // C1/C2: video upload, media player.
  await newMeeting(p, { title: 'Acme Defense Discovery Call', kind: 'Video file', file: KIT('04-sales-discovery.mp4'), template: 'Sales discovery or demo' });
  await p.getByText(/Selected:/).waitFor();
  await submit(p);
  await p.getByRole('heading', { name: 'Action items' }).waitFor({ timeout: 120000 });
  const player = p.getByRole('region', { name: 'Meeting media player' });
  await player.waitFor();
  if (!(await player.locator('video').count())) throw new Error('no <video> element for a video meeting');
  await p.getByRole('button', { name: 'Fast forward 10 seconds' }).click();
  ok('video upload completes; sticky video player with controls');
  const play = p.getByRole('button', { name: /^Play from / }).first();
  if (await play.count()) {
    await play.click();
    await p.waitForFunction(() => { const v = document.querySelector('video'); return v && v.currentTime > 0; }, null, { timeout: 10000 });
    ok('evidence "Play from" seeks the video');
  }

  // G1: bad files rejected in the UI.
  for (const [file, kind, re] of [
    ['13-unsupported-format.zip', 'Audio file', /isn't supported|not supported|MP3, WAV, M4A/i],
    ['11-fake-disguised-pdf.mp3', 'Audio file', /couldn't read this file/i],
    ['12-empty-corrupted.mp4', 'Video file', /couldn't read this file|empty/i],
  ]) {
    await newMeeting(p, { title: `Bad ${file}`, kind, file: KIT(file) });
    const shown = p.getByRole('alert').filter({ hasText: re });
    if (!(await shown.count())) {
      await submit(p).catch(() => {});
      await shown.first().waitFor({ timeout: 15000 });
    }
    ok(`refuses ${file} with its FSD message`);
  }

  // E: issue-tracker export and follow-up email on the SRT meeting.
  await p.goto(srtUrl);
  await p.getByRole('button', { name: /Export/ }).first().click();
  const exp = p.getByRole('dialog', { name: 'Export notes' });
  await exp.getByRole('button', { name: 'Copy GitHub Issues' }).click();
  await p.waitForFunction(async () => (await navigator.clipboard.readText()).includes('>'), null, { timeout: 10000 });
  ok('GitHub Issues export copied with evidence quotes');
  await exp.getByRole('button', { name: /Close/ }).first().click();
  await p.getByRole('button', { name: 'More actions' }).click();
  await p.getByRole('menuitem', { name: 'Draft follow-up email' }).click();
  await p.getByText('Subject:').first().waitFor({ timeout: 30000 });
  ok('follow-up email draft');
  await p.keyboard.press('Escape');

  // F4: share link opens signed out, then stops working once turned off.
  await p.getByRole('button', { name: 'Share' }).click();
  const share = p.getByRole('dialog', { name: 'Share read-only notes' });
  await share.getByRole('button', { name: 'Create link' }).click();
  const link = await share.getByLabel('Share link').inputValue();
  const anon = await browser.newContext();
  const ap = await anon.newPage();
  await ap.goto(link);
  await ap.getByRole('heading', { name: 'Acme Corp On-Premise Rollout' }).waitFor();
  if (await ap.getByRole('tab', { name: 'Transcript' }).count()) throw new Error('shared page exposes the transcript');
  await share.getByRole('button', { name: /^Turn off link/ }).first().click();
  await p.waitForTimeout(500);
  await ap.reload();
  await ap.getByText('This link has expired or was turned off.', { exact: false }).waitFor();
  await anon.close();
  ok('share link: read-only signed out, no transcript, dead after Turn off');
  await p.keyboard.press('Escape');

  // F5: workspace invite, join, move a meeting, member can read it.
  const B = await newUser(browser, 'bob', 'Bob Patel');
  await p.goto(`${WEB}/workspaces`);
  await p.getByLabel('New workspace name').fill('Core Engineering');
  await p.getByRole('button', { name: 'Create workspace' }).click();
  await p.getByRole('heading', { name: 'Core Engineering' }).waitFor();
  await p.getByLabel('Email address').fill(B.email);
  await p.getByRole('button', { name: 'Create invitation link' }).click();
  const invite = await p.getByLabel('Invitation link').inputValue();
  await B.p.goto(invite);
  await B.p.getByRole('button', { name: 'Join workspace' }).click();
  await B.p.getByRole('heading', { name: 'Core Engineering' }).waitFor();
  await p.goto(srtUrl);
  await p.getByRole('button', { name: 'More actions' }).click();
  await p.getByRole('menuitem', { name: 'Move to workspace' }).click();
  await p.getByRole('button', { name: 'Move meeting' }).click();
  await p.getByRole('dialog').waitFor({ state: 'detached' });
  await B.p.goto(srtUrl);
  await B.p.getByRole('heading', { name: 'Acme Corp On-Premise Rollout' }).waitFor();
  ok('workspace: invite, join, move meeting, member reads it');

  // F2: Ask your meetings returns an answer with sources.
  await p.goto(`${WEB}/ask`);
  await p.getByLabel('Question', { exact: true }).fill('What did we agree with Acme about the rollout?');
  await p.getByRole('button', { name: 'Ask', exact: true }).click();
  await p.getByRole('list', { name: 'Sources' }).or(p.getByText(/couldn't find|not found|No answer/i)).first().waitFor({ timeout: 60000 });
  ok('Ask your meetings answers (with sources, or says it found nothing)');

  await B.ctx.close();
  await A.ctx.close();
  await browser.close();
  const real = errors.filter((e) => !/Failed to load resource/.test(e));
  if (real.length) { console.log(real.join('\n')); process.exit(1); }
  console.log('no console or CSP errors');
})().catch((e) => { console.log(`FAIL ${e.message.split('\n')[0]}`); console.log(errors.join('\n')); process.exit(1); });
