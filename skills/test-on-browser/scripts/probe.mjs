// Quick check that Chromium can reach the target. Usage: TARGET_URL=https://... node probe.mjs
import { chromium } from 'playwright';

const url = process.env.TARGET_URL;
if (!url) throw new Error('TARGET_URL is required');

const b = await chromium.launch();
const p = await b.newPage();
const r = await p.goto(url, { waitUntil: 'domcontentloaded', timeout: 45000 });
console.log('status', r.status(), 'title', await p.title(), 'url', p.url());
await b.close();
