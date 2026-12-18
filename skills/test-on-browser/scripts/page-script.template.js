// One async arrow function that runs inside the page. Copy to page-script.js and fill in the steps.
// It must return a JSON string so the result can be checked against what the video shows.
// Pass the whole text inline to Chrome DevTools MCP `evaluate_script`, or let record.mjs run it.
async () => {
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  const log = [];

  // On-screen label so the video explains itself. Sits at the bottom to stay off the page header.
  const caption = (text) => {
    let el = document.getElementById('__cap');
    if (!el) {
      el = document.createElement('div');
      el.id = '__cap';
      el.style.cssText =
        'position:fixed;z-index:2147483646;bottom:14px;left:50%;transform:translateX(-50%);background:#111c;color:#fff;font:600 18px system-ui;padding:8px 18px;border-radius:8px;border:1px solid #fff5;pointer-events:none';
      document.body.appendChild(el);
    }
    el.textContent = text;
  };

  // Wait until loading placeholders and spinners are gone, then hold so the viewer can read the result.
  const settle = async () => {
    for (let i = 0; i < 40; i++) {
      await sleep(500);
      if (!document.querySelector('[class*="keleton"]') && !/Loading/.test(document.body.innerText.slice(0, 4000))) break;
    }
    await sleep(3000);
  };

  caption('Step 1: describe what is about to happen');
  await sleep(2500);
  // document.querySelector('...').click();
  await settle();
  log.push({ step: 'step 1', result: 'read the value that proves it worked' });

  return JSON.stringify(log);
}
