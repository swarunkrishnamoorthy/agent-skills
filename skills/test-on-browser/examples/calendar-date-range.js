// Example page script for one kind of calendar date picker: two months side by side, day buttons
// labelled "November 2, 2026", previous and next month arrows, and an OK button. It sets a rolling
// past week and a rolling past year, then reads a summary card. Adapt the selectors and the two
// constants below to your page, or start from page-script.template.js instead.
async () => {
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  const log = [];
  const SUMMARY_LABEL = 'Number of transactions';
  const ERROR_TEXT = /could not be loaded/;

  const MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];
  const today = new Date();
  const daysAgo = (n) => new Date(today.getFullYear(), today.getMonth(), today.getDate() - n);
  const dayLabel = (d) => `${MONTHS[d.getMonth()]} ${d.getDate()}, ${d.getFullYear()}`;
  const shortLabel = (d) => `${MONTHS[d.getMonth()].slice(0, 3)} ${d.getDate()}, ${d.getFullYear()}`;
  const monthIndex = (d) => d.getFullYear() * 12 + d.getMonth();
  // The picker opens with last month on the left and this month on the right.
  const pressesToShow = (d) => Math.max(0, monthIndex(today) - monthIndex(d) - 1);

  const weekStart = daysAgo(7);
  const yearStart = daysAgo(364);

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

  const monthHeads = () =>
    [...document.querySelectorAll('*')].filter(
      (e) => e.children.length === 0 && /^[A-Z][a-z]+ \d{4}$/.test(e.textContent.trim()),
    );
  const prevButton = () => {
    const first = monthHeads()[0];
    return [...document.querySelectorAll('button')]
      .filter((b) => first.compareDocumentPosition(b) & Node.DOCUMENT_POSITION_PRECEDING)
      .pop();
  };
  const nextButton = () => {
    const heads = monthHeads();
    const last = heads[heads.length - 1];
    return [...document.querySelectorAll('button')].find(
      (b) => last.compareDocumentPosition(b) & Node.DOCUMENT_POSITION_FOLLOWING,
    );
  };
  const dateButton = () =>
    [...document.querySelectorAll('button[aria-haspopup="dialog"]')].find((b) =>
      /^(Last 30 days|Last 7 days|[A-Z][a-z]{2} \d{1,2}, \d{4})/.test(b.textContent.trim()),
    );
  const day = (label) => document.querySelector(`button[aria-label="${label}"]`);

  const summary = () => {
    if (ERROR_TEXT.test(document.body.innerText)) return 'ERROR: the page reported a load failure';
    const label = [...document.querySelectorAll('*')].find(
      (e) => e.children.length === 0 && e.textContent.trim() === SUMMARY_LABEL,
    );
    const card = label && label.parentElement;
    return card ? card.innerText.replace(/\s+/g, ' ') : 'summary not found';
  };
  const settle = async () => {
    for (let i = 0; i < 40; i++) {
      await sleep(500);
      if (!document.querySelector('[class*="keleton"]') && !/Loading/.test(document.body.innerText.slice(0, 4000))) break;
    }
    await sleep(3000);
  };

  async function pickRange(startLabel, endLabel, back, forward) {
    dateButton().click();
    await sleep(1200);
    for (let i = 0; i < back; i++) {
      prevButton().click();
      await sleep(250);
    }
    day(startLabel).click();
    await sleep(900);
    for (let i = 0; i < forward; i++) {
      nextButton().click();
      await sleep(250);
    }
    day(endLabel).click();
    await sleep(1200);
    [...document.querySelectorAll('button')].find((b) => b.textContent.trim() === 'OK').click();
    await settle();
  }

  caption('Date range demo');
  await sleep(2500);

  caption(`Past week: ${shortLabel(weekStart)} - ${shortLabel(today)}`);
  await pickRange(dayLabel(weekStart), dayLabel(today), pressesToShow(weekStart), pressesToShow(weekStart));
  log.push({ range: 'past week', label: dateButton().textContent.trim(), summary: summary() });
  await sleep(3000);

  caption(`Past year: ${shortLabel(yearStart)} - ${shortLabel(today)}`);
  await pickRange(dayLabel(yearStart), dayLabel(today), pressesToShow(yearStart), pressesToShow(yearStart));
  log.push({ range: 'past year', label: dateButton().textContent.trim(), summary: summary() });
  await sleep(3500);
  window.scrollBy(0, 400);
  await sleep(2500);
  window.scrollTo(0, 0);
  await sleep(1500);

  return JSON.stringify(log);
}
