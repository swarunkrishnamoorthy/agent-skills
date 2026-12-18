import { readFileSync } from 'node:fs';
import { createHmac } from 'node:crypto';

// creds.json: { "username": "...", "password": "...", "totp": "BASE32 SECRET (optional)" }
export function loadCreds() {
  return JSON.parse(readFileSync(process.env.CREDS_FILE ?? 'creds.json', 'utf8'));
}

function base32(s) {
  const a = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ234567';
  let bits = '';
  for (const c of s.replace(/=+$/, '').toUpperCase()) bits += a.indexOf(c).toString(2).padStart(5, '0');
  const bytes = [];
  for (let i = 0; i + 8 <= bits.length; i += 8) bytes.push(parseInt(bits.slice(i, i + 8), 2));
  return Buffer.from(bytes);
}

// 6-digit code that is valid for about 30 seconds. Generate it right before typing it.
export function totp(secret, t = Date.now()) {
  const ctr = Buffer.alloc(8);
  ctr.writeBigUInt64BE(BigInt(Math.floor(t / 30000)));
  const h = createHmac('sha1', base32(secret)).update(ctr).digest();
  const o = h[h.length - 1] & 15;
  const n = ((h[o] & 0x7f) << 24) | (h[o + 1] << 16) | (h[o + 2] << 8) | h[o + 3];
  return String(n % 1e6).padStart(6, '0');
}
