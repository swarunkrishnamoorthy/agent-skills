// Opens TARGET_URL with the saved session, runs the page script, and records a video to video/*.webm.
//
// Required env: TARGET_URL
// Optional env: PAGE_SCRIPT (default page-script.js), READY_TEXT (regex to wait for before the script starts)
import { readFileSync, mkdirSync } from 'node:fs';
import { open } from './common.mjs';

const target = process.env.TARGET_URL;
if (!target) throw new Error('TARGET_URL is required');
const script = readFileSync(process.env.PAGE_SCRIPT ?? 'page-script.js', 'utf8');

mkdirSync('video', { recursive: true });
const { b, ctx, p } = await open({ recordVideo: { dir: 'video', size: { width: 1440, height: 900 } } });
await p.goto(target, { waitUntil: 'domcontentloaded' });
if (process.env.READY_TEXT) {
  await p.waitForFunction((pattern) => new RegExp(pattern).test(document.body.innerText), process.env.READY_TEXT, {
    timeout: 45000,
    polling: 500,
  });
}
console.log(await p.evaluate(`(${script})()`));
await ctx.close();
await b.close();
