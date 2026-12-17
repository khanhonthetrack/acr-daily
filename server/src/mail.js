// Sending an email: the one place that knows who sends them (Cloudflare Email Sending, the user, 17 Dec 2026). Off until
// wrangler.toml has the EMAIL binding and EMAIL_FROM (SETUP.md): then everything that needs an email says it is off and
// the sign-in offers Steam only. EMAIL_DEV = "1" with DEV_LOGIN = "1" (a local server only): nothing is sent, the caller
// gets the mail back to show.

const dev = (env) => env.DEV_LOGIN === '1' && env.EMAIL_DEV === '1';
export const mailOn = (env) => dev(env) || !!(env.EMAIL && env.EMAIL_FROM);

/** {to, subject, text, html} sent. -> {ok: true} | {ok: false, why: 'off' | 'full' (the day's quota) | 'address' (it
 *  takes no mail from us) | 'failed'}; on a local server {ok: true, dev: the mail}. Never throws, and never logs the
 *  address. */
export async function sendMail(env, { to, subject, text, html }) {
  if (dev(env)) return { ok: true, dev: { subject, text } };
  if (!mailOn(env)) return { ok: false, why: 'off' };
  try {
    await env.EMAIL.send({ to, from: { email: env.EMAIL_FROM, name: 'ACR Daily' }, subject, text, html });
    return { ok: true };
  } catch (e) {
    const code = String((e && e.code) || '');
    console.error('mail', code || (e && e.name) || 'error');
    return { ok: false, why: /DAILY_LIMIT|RATE_LIMIT/.test(code) ? 'full' : /RECIPIENT/.test(code) ? 'address' : 'failed' };
  }
}
