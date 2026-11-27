// Mailpit helpers for the browser tests (local stack: http://127.0.0.1:54324).
const MAILPIT = process.env.MAILPIT || 'http://127.0.0.1:54324';

/** Link from the newest email to `email` whose subject matches `subject` (waits up to 10 s). */
async function waitForLink(email, subject) {
  for (let i = 0; i < 20; i++) {
    const list = await (await fetch(`${MAILPIT}/api/v1/messages`)).json();
    const m = list.messages.find((x) => x.To.some((t) => t.Address === email) && subject.test(x.Subject));
    if (m) {
      const msg = await (await fetch(`${MAILPIT}/api/v1/message/${m.ID}`)).json();
      const body = `${msg.Text || ''}\n${msg.HTML || ''}`;
      const link = (body.match(/https?:\/\/[^\s"'<>]+\/verify\?[^\s"'<>]+/) || [])[0];
      if (link) return link.replace(/&amp;/g, '&');
    }
    await new Promise((r) => setTimeout(r, 500));
  }
  throw new Error(`no email matching ${subject} for ${email}`);
}

/** DD-06: after "Create account", confirm the address like a user would and land signed in. */
async function confirmSignup(page, email) {
  await page.getByText('Check your inbox to verify your email.').waitFor();
  await page.goto(await waitForLink(email, /Confirm your MeetWise account/));
}

module.exports = { waitForLink, confirmSignup };
