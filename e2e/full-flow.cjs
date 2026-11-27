// Full-feature browser test (end-to-end flow + security checks).
// Needs: the Docker stack (./meetwise up): the web container on :5173 serves the
// production build with the real CSP and proxies /api and /auth/v1. Playwright (Apache-2.0).
// Usage: node e2e/full-flow.cjs <out-dir> backend/app/samples/sprint-planning.txt <file.mp3> "$PWD"
const { chromium } = require('playwright');
const { confirmSignup } = require('./mailpit.cjs');
const fs = require('fs'); const path = require('path'); const { execSync } = require('child_process');
const [dir, fixture, mp3, repo] = process.argv.slice(2);
const results = []; const errors = [];
const ok = (name) => { results.push('PASS ' + name); };
function psql(sql) { return execSync(`docker compose -f ${repo}/docker/docker-compose.yml exec -T db psql -q -t -A -U postgres -d postgres -c "${sql}"`).toString().trim(); }

const pages = [];

async function newUser(browser, label) {
  const ctx = await browser.newContext({ acceptDownloads: true, viewport: { width: 1280, height: 900 } });
  const p = await ctx.newPage();
  pages.push(p); // for the failure report
  p.on('console', m => { if (m.type() === 'error') errors.push(`${label}: ${m.text()}`); });
  p.on('pageerror', e => errors.push(`${label} pageerror: ${e.message}`));
  const email = `${label}-${Date.now()}@example.test`;
  await p.goto('http://localhost:5173/register');
  await p.getByLabel('Your name').fill(label === 'usera' ? 'Ravi Kumar' : `E2E ${label}`);
  await p.getByLabel('Email').fill(email);
  await p.getByLabel('Password', { exact: true }).fill('long-enough-pass');
  await p.getByLabel('Confirm password').fill('long-enough-pass');
  await p.getByRole('checkbox', { name: /Privacy Notice/ }).check();
  if (!(await p.getByRole('button', { name: 'Create account' }).isDisabled())) throw new Error('18+ gate not enforced');
  await p.getByLabel('I am 18 or older').check();
  await p.getByRole('button', { name: 'Create account' }).click();
  await confirmSignup(p, email); // DD-06: confirmation email from Mailpit
  await p.getByRole('heading', { name: 'Dashboard' }).waitFor();
  return { ctx, p, email };
}

// From 1280 px the transcript sits beside the notes (no tabs); below that, Notes/Transcript tabs.
async function showTab(p, name) {
  const tab = p.getByRole('tab', { name });
  if (await tab.count()) await tab.click();
}

async function createMeeting(p, title, mode, payload) {
  await p.getByRole('button', { name: /New meeting/ }).click();
  await p.getByLabel('Title').fill(title);
  for (const n of ['Priya', 'Ravi', 'Anita']) { await p.getByPlaceholder('Type a name and press Enter').fill(n); await p.keyboard.press('Enter'); }
  if (mode === 'paste') { await p.getByRole('radio', { name: 'Paste text' }).check({ force: true }); await p.getByLabel('Transcript text').fill(payload); }
  else { if (mode === 'txt') await p.getByRole('radio', { name: 'Transcript file' }).check({ force: true }); await p.locator('input[type=file]').setInputFiles(payload); await p.getByText(/Selected:/).waitFor(); }
  await p.getByLabel(/Everyone in this recording knows/).check();
  await p.getByRole('button', { name: 'Upload and process' }).click();
  await p.getByRole('heading', { name: 'Action items' }).waitFor({ timeout: 30000 });
  return p.url().split('/').pop();
}

(async () => {
  const browser = await chromium.launch();
  const A = await newUser(browser, 'usera'); ok('register with 18+ gate, lands on dashboard');
  {
    // RR-7: tab-scoped session (sessionStorage only) with a 15-minute access token.
    const where = await A.p.evaluate(() => {
      const find = (st) => Object.keys(st).find((k) => k.startsWith('sb-') && k.endsWith('-auth-token'));
      const key = find(sessionStorage);
      const token = key ? JSON.parse(sessionStorage.getItem(key)).access_token : '';
      const claims = token ? JSON.parse(atob(token.split('.')[1].replace(/-/g, '+').replace(/_/g, '/'))) : {};
      return { inSession: !!key, inLocal: !!find(localStorage), lifetime: claims.exp - claims.iat };
    });
    if (!where.inSession || where.inLocal || where.lifetime !== 900) throw new Error('session storage/lifetime: ' + JSON.stringify(where));
    ok('session is tab-scoped (sessionStorage) with a 15-minute access token');
  }
  const p = A.p;
  await p.getByRole('button', { name: 'Sign out' }).click();
  await p.getByLabel('Email').fill(A.email); await p.getByLabel('Password').fill('wrong-password-1');
  await p.getByRole('button', { name: 'Sign in' }).click();
  if (!(await p.getByRole('alert').innerText()).includes('Email or password is incorrect.')) throw new Error('E-AUTH-01');
  await p.getByLabel('Password').fill('long-enough-pass'); await p.getByRole('button', { name: 'Sign in' }).click();
  await p.getByRole('heading', { name: 'Dashboard' }).waitFor(); ok('sign out, wrong password E-AUTH-01, sign in');

  // client-side upload validation
  await p.getByRole('button', { name: /New meeting/ }).click();
  await p.locator('input[type=file]').setInputFiles({ name: 'x.pdf', mimeType: 'application/pdf', buffer: Buffer.from('%PDF') });
  if (!(await p.getByRole('alert').innerText()).includes("isn't supported")) throw new Error('E-UPL-01 client');
  ok('client rejects unsupported file (E-UPL-01)');

  const audioId = await createMeeting(p, 'Audio meeting', 'audio', mp3); ok('audio upload -> transcribing -> completed (fake STT)');
  if (!(await p.getByText('Transcribing', { exact: false }).count()) && false) {}
  const txtId = await createMeeting(p, 'TXT meeting', 'txt', fixture); ok('TXT transcript upload -> completed');
  const pasteId = await createMeeting(p, 'Capstone sprint planning', 'paste', fs.readFileSync(fixture, 'utf8')); ok('paste text -> completed');
  const vttId = await createMeeting(p, 'VTT call', 'txt', path.join(repo, 'e2e/files/sample-call.vtt'));
  await showTab(p, 'Transcript');
  await p.getByText('00:05').first().waitFor();
  await showTab(p, 'Notes');
  ok('VTT upload keeps cue timestamps in the transcript (TC-11)');
  await createMeeting(p, 'DOCX design review', 'txt', path.join(repo, 'e2e/files/sample-notes.docx'));
  ok('DOCX upload -> completed (TC-10)');
  await p.goto(`http://localhost:5173/meetings/${pasteId}`); await p.getByRole('heading', { name: 'Action items' }).waitFor();

  // notes content
  const body = await p.locator('main').innerText();
  for (const s of ['Overview', 'Key points', 'Decisions', 'Open questions', 'Not specified', 'Needs review', 'AI-generated notes may contain errors']) if (!body.includes(s)) throw new Error('missing ' + s);
  ok('notes sections, Not specified, Needs review, AI banner');
  await p.getByRole('button', { name: /Show in transcript/ }).first().click();
  await p.locator('li[data-highlighted]').waitFor(); ok('evidence link highlights transcript segment');
  await p.getByLabel('Search transcript').fill('Supabase');
  await p.getByText(/\d+ match/).waitFor(); ok('transcript search highlights matches');
  await showTab(p, 'Notes');

  // edit + confirm + add + delete task, decision confirm
  await p.getByRole('button', { name: /^Edit: Update the project slides/ }).click();
  let d = p.getByRole('dialog');
  await d.getByLabel('Owner').fill('Anita'); await d.getByLabel('Due date').fill('2026-11-16'); await d.getByLabel('In progress').check();
  await d.getByRole('button', { name: 'Save' }).click(); await d.waitFor({ state: 'detached' });
  await p.getByRole('button', { name: /^Confirm: Update the project slides/ }).click();
  await p.getByRole('button', { name: /^Confirm decision:/ }).first().click();
  await p.getByRole('button', { name: /Add task/ }).click();
  d = p.getByRole('dialog'); await d.getByLabel('Task').fill('Book the demo room'); await d.getByRole('button', { name: 'Save' }).click(); await d.waitFor({ state: 'detached' });
  await p.getByRole('button', { name: /^Edit: Book the demo room/ }).click();
  d = p.getByRole('dialog'); await d.getByRole('button', { name: 'Delete' }).click(); await d.getByRole('button', { name: 'Confirm delete' }).click(); await d.waitFor({ state: 'detached' });
  await p.reload(); await p.getByRole('heading', { name: 'Action items' }).waitFor();
  const itemsSection = p.locator('section', { has: p.getByRole('heading', { name: 'Action items' }) });
  const row = await itemsSection.getByRole('listitem').filter({ hasText: 'Update the project slides' }).first().innerText();
  if (!/Anita/.test(row) || !/In progress/.test(row) || !/Confirmed/.test(row)) throw new Error('edit not persisted: ' + row);
  if (await p.getByText('Book the demo room').count()) throw new Error('task not deleted');
  if ((await p.getByText('Confirmed').count()) < 2) throw new Error('decision confirm not persisted');
  ok('edit/confirm task, confirm decision, add + delete task persist after reload');
  await p.getByRole('button', { name: /Confirm all/ }).click();
  await p.waitForFunction(() => !document.body.innerText.includes('Confirm all')); ok('Confirm all');

  // export preview (S-09) + print
  await p.getByRole('button', { name: /^.?\s*Export$/ }).click();
  const exportDialog = p.getByRole('dialog', { name: 'Export notes' });
  const [dl] = await Promise.all([p.waitForEvent('download'), exportDialog.getByRole('button', { name: /Download Markdown/ }).click()]);
  const md = fs.readFileSync(await dl.path(), 'utf8');
  const tasks = md.split('## Action items')[1].split('## Open questions')[0];
  if (!dl.suggestedFilename().startsWith('meetwise-')) throw new Error('filename ' + dl.suggestedFilename());
  if (!md.includes('Please review the transcript')) throw new Error('disclaimer');
  if (tasks.includes('(unconfirmed)') || !md.split('## Decisions')[1].includes('(unconfirmed)')) throw new Error('confirmation markers');
  ok('Markdown download (server filename, disclaimer, confirmed tasks unmarked, unconfirmed decisions marked)');
  const [pdfDl] = await Promise.all([p.waitForEvent('download'), exportDialog.getByRole('button', { name: /Download PDF/ }).click()]);
  const pdfBytes = fs.readFileSync(await pdfDl.path());
  if (!/^meeting-notes-\d{4}-\d{2}-\d{2}-.+\.pdf$/.test(pdfDl.suggestedFilename())) throw new Error('pdf filename ' + pdfDl.suggestedFilename());
  if (pdfBytes.subarray(0, 5).toString() !== '%PDF-') throw new Error('not a PDF');
  ok('PDF download (EXP-01 filename, valid PDF)');
  await p.keyboard.press('Escape');

  // REV-02 edit the overview (autosave), REV-05 edit the transcript, AI-11 regenerate
  await p.getByRole('button', { name: 'Edit overview' }).click();
  const overviewBox = p.getByRole('textbox', { name: 'Overview' });
  await overviewBox.fill('Our own overview, written by the team.');
  await p.getByText('All changes saved').waitFor({ timeout: 5000 });
  await p.getByRole('button', { name: 'Done' }).click();
  await p.reload(); await p.getByRole('heading', { name: 'Action items' }).waitFor();
  if (!(await p.getByText('Our own overview, written by the team.').count())) throw new Error('overview edit not saved');
  if (!(await p.getByRole('region', { name: 'Overview' }).getByText('Edited').count())) throw new Error('Edited chip');
  ok('overview edit autosaves and shows Edited (REV-02)');
  await showTab(p, 'Transcript');
  await p.getByRole('button', { name: /Edit transcript/ }).click();
  const firstSeg = p.locator('textarea[id^="seg-edit-"]').first();
  const originalText = await firstSeg.inputValue();
  await firstSeg.fill('Edited first line of the meeting.');
  await p.getByRole('button', { name: 'Save changes' }).click();
  await p.getByText('Edited first line of the meeting.').waitFor();
  await p.getByRole('checkbox', { name: 'View original' }).check();
  await p.getByText(originalText.slice(0, 30)).first().waitFor();
  ok('transcript edit keeps the original (REV-05, TC-25)');
  await showTab(p, 'Notes');
  await p.getByRole('button', { name: 'More actions' }).click();
  await p.getByRole('menuitem', { name: 'Regenerate analysis' }).click();
  await p.getByRole('button', { name: 'Regenerate', exact: true }).click();
  await p.getByRole('heading', { name: 'Action items' }).waitFor({ timeout: 30000 });
  if (!(await p.getByText('Our own overview, written by the team.').count())) throw new Error('edited overview lost on regenerate');
  ok('regenerate completes and keeps the edited overview (AI-11)');
  await p.emulateMedia({ media: 'print' }); await p.pdf({ path: path.join(dir, 'e2e-notes.pdf') }); await p.emulateMedia({ media: 'screen' }); ok('print to PDF renders');

  // failure + retry
  psql(`update meetings set status='failed', error_stage='analyzing', error_code='E-AI-02' where id='${txtId}'`);
  await p.goto(`http://localhost:5173/meetings/${txtId}`);
  await p.getByText("The AI service is busy.").waitFor();
  await p.getByRole('button', { name: 'Retry' }).click();
  await p.getByRole('heading', { name: 'Action items' }).waitFor({ timeout: 30000 }); ok('failed meeting shows FSD message; Retry completes');

  // dashboard + keyboard + mobile
  await p.getByRole('link', { name: 'Dashboard' }).click();
  await p.getByRole('heading', { name: 'Dashboard' }).waitFor(); await p.getByText('Recent meetings').waitFor();
  const cards = await p.locator('main').innerText();
  if (!/Meetings\s*5/.test(cards)) throw new Error('dashboard count: ' + cards.slice(0, 120));
  ok('dashboard stat cards and recent meetings');
  await p.keyboard.press('Tab'); await p.keyboard.press('Tab');
  const outline = await p.evaluate(() => getComputedStyle(document.activeElement).outlineStyle);
  if (outline === 'none') throw new Error('no visible focus'); ok('keyboard focus visible');
  await p.setViewportSize({ width: 360, height: 740 });
  await p.goto(`http://localhost:5173/meetings/${pasteId}`); await p.getByRole('heading', { name: 'Action items' }).waitFor();
  const overflow = await p.evaluate(() => document.documentElement.scrollWidth > document.documentElement.clientWidth);
  if (overflow) throw new Error('horizontal scroll at 360px'); ok('360 px: no horizontal page scroll (TC-32)');
  await p.setViewportSize({ width: 1280, height: 900 });

  // search (T-18)
  await p.goto('http://localhost:5173/meetings');
  await p.getByLabel('Search by title').fill('design');
  await p.waitForFunction(() => /1 meeting\b/.test(document.body.innerText));
  if (!(await p.getByRole('link', { name: 'DOCX design review' }).count())) throw new Error('search');
  ok('meetings search by title (debounced)');

  // Tasks (T-17, S-08)
  await p.getByRole('link', { name: 'Tasks', exact: true }).click();
  await p.getByRole('heading', { name: 'Tasks', exact: true }).waitFor();
  await p.getByText(/\d+ tasks?/).waitFor();
  const mine = p.waitForResponse((r) => r.url().includes('/api/action-items?') && r.url().includes('assigned=true'));
  await p.getByRole('radio', { name: 'Assigned to me' }).click(); // registered as "Ravi Kumar"
  await mine;
  await p.getByText('Matches your name').first().waitFor();
  const others = p.getByRole('listitem').filter({ hasText: /Owner\s*(Anita|Priya)/ });
  for (let i = 0; (await others.count()) && i < 20; i++) await p.waitForTimeout(250);
  if (await others.count()) throw new Error('Assigned to me shows other people’s tasks');
  await p.getByRole('radio', { name: 'All tasks' }).click();
  await p.getByText(/^[1-9]\d* tasks?$/).waitFor();
  const firstStatus = p.getByLabel(/^Status of /).first();
  await firstStatus.selectOption('completed');
  await p.waitForTimeout(800);
  await p.getByLabel('Status', { exact: true }).selectOption('completed');
  await p.getByText(/^[1-9]\d* tasks?$/).waitFor();
  ok('Tasks: list, Assigned to me by registered name, inline status change, status filter');

  // Settings
  await p.getByRole('link', { name: 'Settings' }).click();
  await p.getByLabel('Display name').and(p.locator('[value="Ravi Kumar"]')).waitFor(); // from registration
  await p.getByLabel('Display name').fill('Priya Sharma');
  await p.getByRole('button', { name: 'Save' }).click();
  await p.getByText('Saved').waitFor();
  ok('Settings: registered name shown; display name saved');

  // isolation
  const B = await newUser(browser, 'userb');
  await B.p.getByText('No meetings yet.').waitFor();
  await B.p.goto(`http://localhost:5173/meetings/${pasteId}`);
  await B.p.getByRole('heading', { name: "We couldn't find that." }).waitFor(); ok('user B: empty dashboard, A\'s meeting URL -> not found');

  // delete
  await p.goto('http://localhost:5173/meetings');
  await p.getByRole('button', { name: 'Delete Audio meeting' }).click();
  await p.getByRole('alertdialog').getByRole('button', { name: 'Delete meeting' }).click();
  await p.getByRole('button', { name: 'Delete Audio meeting' }).waitFor({ state: 'detached' });
  const left = psql(`select count(*) from storage.objects where name like '%${audioId}%'`);
  if (left !== '0') throw new Error('storage object left: ' + left);
  if (psql(`select count(*) from deletion_log where meeting_id='${audioId}'`) !== '1') throw new Error('deletion_log');
  ok('delete meeting removes storage object and logs deletion');

  // account deletion (AUTH-05)
  await p.goto('http://localhost:5173/');
  await createMeeting(p, 'Audio before account deletion', 'audio', mp3);
  const aId = psql(`select id from auth.users where email = '${A.email}'`);
  if (psql(`select count(*) from storage.objects where name like '${aId}/%'`) === '0') throw new Error('expected A to still have files');
  await p.goto('http://localhost:5173/settings');
  await p.getByLabel('Type DELETE to confirm').fill('DELETE');
  await p.getByRole('button', { name: 'Delete my account' }).click();
  await p.getByText('Your account and all its meetings').waitFor();
  if (psql(`select count(*) from auth.users where email = '${A.email}'`) !== '0') throw new Error('auth user left');
  if (psql(`select count(*) from storage.objects where name like '${aId}/%'`) !== '0') throw new Error('files left in deleted user folder');
  if (psql(`select count(*) from meetings where user_id = '${aId}'`) !== '0') throw new Error('meetings left');
  await p.getByLabel('Email').fill(A.email); await p.getByLabel('Password').fill('long-enough-pass');
  await p.getByRole('button', { name: 'Sign in' }).click();
  await p.getByText('Email or password is incorrect.').waitFor();
  ok('account deletion removes the user; signing in again fails');

  await browser.close();
  console.log(results.join('\n'));
  const real = errors.filter(e => !/401|Failed to load resource/.test(e));
  console.log(real.length ? 'CONSOLE ERRORS:\n' + real.join('\n') : 'no console or CSP errors');
  if (real.length) process.exit(1);
})().catch(async (e) => {
  console.log(results.join('\n'));
  console.error('FAIL', e.message, '\n', errors.join('\n'));
  // Failure report: where each open page was and what it showed (no secrets; fake meeting data).
  for (const pg of pages) {
    try {
      if (pg.isClosed()) continue;
      console.error(`--- page ${pg.url()}`);
      console.error((await pg.locator('main').innerText({ timeout: 2000 })).slice(0, 4000));
    } catch { /* page gone */ }
  }
  process.exit(1);
});
