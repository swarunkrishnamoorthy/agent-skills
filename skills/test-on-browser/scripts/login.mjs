// Logs in with a username, password and optional authenticator code, then saves the session to state.json.
//
// Required env: LOGIN_URL, USERNAME_SELECTOR, PASSWORD_SELECTOR, SUBMIT_SELECTOR
// Optional env: CODE_SELECTOR (the 2-step code input), CREDS_FILE, STATE_FILE
import { chromium } from 'playwright';
import { loadCreds, totp } from './creds.mjs';
import { ARGS } from './common.mjs';

const env = (name) => {
  const value = process.env[name];
  if (!value) throw new Error(`${name} is required`);
  return value;
};

const loginUrl = env('LOGIN_URL');
const c = loadCreds();
const b = await chromium.launch({ args: ARGS });
const ctx = await b.newContext({ viewport: { width: 1440, height: 900 } });
const p = await ctx.newPage();

await p.goto(loginUrl, { waitUntil: 'domcontentloaded' });
await p.fill(env('USERNAME_SELECTOR'), c.username);
await p.fill(env('PASSWORD_SELECTOR'), c.password);
await p.click(env('SUBMIT_SELECTOR'));

if (process.env.CODE_SELECTOR) {
  await p.waitForSelector(process.env.CODE_SELECTOR, { timeout: 60000 });
  await p.fill(process.env.CODE_SELECTOR, totp(c.totp));
  await p.keyboard.press('Enter');
}

const loginPath = new URL(loginUrl).pathname;
await p.waitForURL((u) => !u.pathname.startsWith(loginPath), { timeout: 30000 });
console.log('logged in, url:', p.url());
await ctx.storageState({ path: process.env.STATE_FILE ?? 'state.json' });
await b.close();
