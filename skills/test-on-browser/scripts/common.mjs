import { chromium } from 'playwright';

// Headless Chromium blocks pages from calling APIs on a private network (for example VPN-only hosts)
// unless these flags and the permission below are set. Harmless for public sites.
export const ARGS = [
  '--disable-features=LocalNetworkAccessChecks,PrivateNetworkAccessSendPreflights,PrivateNetworkAccessRespectPreflightResults,BlockInsecurePrivateNetworkRequests',
];

export async function open(extra = {}) {
  const b = await chromium.launch({ args: ARGS });
  const ctx = await b.newContext({
    viewport: { width: 1440, height: 900 },
    storageState: process.env.STATE_FILE ?? 'state.json',
    ...extra,
  });
  await ctx.grantPermissions(['local-network-access']);
  return { b, ctx, p: await ctx.newPage() };
}
