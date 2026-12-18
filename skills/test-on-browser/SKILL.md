---
name: test-on-browser
description: >-
  Drive a real browser through a web page as a test user and produce a screen
  recording of it. Covers five methods with setup, login, recording steps,
  limits and side-chat behavior: Playwright, Chrome DevTools MCP, the Cursor IDE
  browser, a browser subagent, and a subagent that uses Chrome DevTools MCP.
  Use when asked to open a URL, click through a UI, check what a page shows, or
  record a video of it.
disable-model-invocation: true
---

# Test on browser

The deliverable is a screen recording. A method that cannot produce one counts as a failure, and you must say so instead of substituting screenshots.

## Rules

- Test or staging environments only. Never production unless the user says so explicitly in the current chat.
- Get a test login from whatever test-account tool the project provides. Show the user the plan and wait for approval before running it, because picking an account from a shared pool counts as a change.
- Keep the login in `creds.json` in the work folder. Do not repeat the password or authenticator secret in your own words, and delete the file at the end.
- Never record the whole screen. It shows the user's other apps and chats. Record the page, one window, or one region.
- Never click a consent, terms or confirmation button on the user's behalf. See "Blocking dialogs".
- Work folder: `~/agent-artifacts/<date>-<task>/`, with videos in `recordings/`.
- If the site is only reachable on a VPN, connect first.

## Pick a method

| # | Method | Native screen recording | Notes |
| --- | --- | --- | --- |
| 1 | Playwright from the shell | Yes (`recordVideo`) | Repeatable. Needs a login step and one permission fix. |
| 2 | Chrome DevTools MCP | Yes (`screencast_start`) | Easiest to watch. Keeps its own signed-in page. |
| 3 | Cursor IDE browser | **No** | See "Limits of methods 3 and 4". |
| 4 | Browser subagent | **No** | Uses method 3's tools, so the same limit. |
| 5 | Subagent + Chrome DevTools MCP | Yes | Works from a side chat or subagent. |

- Default to method 2 for a one-off demo and method 1 for something to rerun.
- If the user insists on method 3 or 4, say up front that it cannot be recorded without a visible window.

## Step 1: Get a login

- Create or pick a test account with the project's own tool. Wait for the user to approve the plan first.
- Write `creds.json` in the work folder: `{ "username": "...", "password": "...", "totp": "BASE32 SECRET, only if the site asks for a 2-step code" }`.
- Prefer one account per run. A shared account can carry state from earlier runs, such as a dialog someone already accepted.

## Step 2: Log in

The same stages apply to every method.

1. Open the login page. Fill the username and password fields and submit.
2. If a 2-step box appears, enter a 6-digit code made from the authenticator secret.
3. Codes last about 30 seconds. Make one right before typing it. [scripts/creds.mjs](scripts/creds.mjs) exports `loadCreds()` and `totp(secret)`.
4. A login that starts from a deep link usually redirects back to it. Otherwise open the target URL yourself.

For methods 2 to 5, a browser tool needs the username and password as text. Read them with `loadCreds()` and pass them in. Do not echo them in the chat.

## Page script

A page script is one async function that runs inside the page. It shows an on-screen caption for each step, performs the clicks, and returns JSON with what the page showed. Methods 1, 2 and 5 all run the same script, so their recordings match.

- Start from [scripts/page-script.template.js](scripts/page-script.template.js). Copy it to `page-script.js`.
- [examples/calendar-date-range.js](examples/calendar-date-range.js) is a worked example for a calendar date picker. Dates are computed from today.
- Click by selector or label from a snapshot. Calendar-style widgets often expose each day as a button with a label like `November 2, 2026`.
- Return JSON, then check it against what the video shows.

Gotchas:

- With no data in a range, summary cards often disappear and the page shows an empty state. That is real data, not a failure. Say so in the report.
- A backend can answer "could not be loaded" on a large range. Click "Try again" once and note that it happened.
- A page shows only the signed-in account's data. Which ranges have data depends on the account.

## Blocking dialogs

A signed-in account may show a modal on first load, such as updated terms or a consent prompt.

- It can block every click on the page, and Escape and clicking outside may not close it. Then every method fails at the first click.
- Both buttons usually write a decision to the account. On a shared account, other users of it see the change.
- Take a screenshot, read the dialog text, and ask the user which button to click. Do not choose for them.
- Click only the button they approve, once, then continue. Record the decision in the report.

## Method 1: Playwright

```bash
mkdir -p ~/agent-artifacts/<date>-<task> && cd $_
cp ~/.cursor/skills/test-on-browser/scripts/* .
export PATH=~/.nvm/versions/node/v22.23.4/bin:$PATH
npm init -y >/dev/null && npm i playwright && npx playwright install chromium

LOGIN_URL=https://app.example/login \
USERNAME_SELECTOR='#user' PASSWORD_SELECTOR='#pass' SUBMIT_SELECTOR='#submit' \
CODE_SELECTOR='#code' node login.mjs        # CODE_SELECTOR only if there is a 2-step box

TARGET_URL=https://app.example/page READY_TEXT='text that proves the page loaded' node record.mjs
mkdir -p recordings && ffmpeg -i video/*.webm -c:v libx264 -pix_fmt yuv420p recordings/1-playwright.mp4
```

- `login.mjs` saves the session to `state.json`. `record.mjs` reuses it and runs `page-script.js`.
- `probe.mjs` (with `TARGET_URL`) checks that Chromium can reach the site.
- Override file names with `CREDS_FILE`, `STATE_FILE` and `PAGE_SCRIPT`.
- Playwright video has no mouse pointer. Add a small dot that follows `mousemove` in the page script if clicks must be visible.
- Delete `state.json` at the end. It holds a live session.

The permission fix: plain headless Chromium blocks a page from calling APIs on a private network, such as VPN-only hosts. The page then shows a generic error and the console says "Permission was denied for this request to access the `unknown` address space". [scripts/common.mjs](scripts/common.mjs) launches with `--disable-features=LocalNetworkAccessChecks,PrivateNetworkAccessSendPreflights,PrivateNetworkAccessRespectPreflightResults,BlockInsecurePrivateNetworkRequests` and calls `grantPermissions(['local-network-access'])`. Keep both.

## Method 2: Chrome DevTools MCP

Read the tool schemas with `GetDynamicTools` for `user-chrome-devtools` first.

1. `new_page` with the login URL. It may report a 10 second timeout even though the page loads. Use `list_pages` to find the page ID, which every later call needs.
2. Log in: `take_snapshot`, `fill_form` for the username and password, `click` the submit button, then `type_text` with the code and `submitKey: Enter`.
3. `navigate_page` to the target URL, then `wait_for` text that proves the page loaded.
4. `screencast_start` with the page ID. Do not pass `filePath`: it rejects paths outside the workspace roots and returns its own temp path.
5. `evaluate_script` with the text of the page script inline as `function`, and `waitForStableDom: false`. `sourcePath` is rejected for the same workspace-root reason.
6. `screencast_stop`, then `cp` the mp4 from the temp path into `recordings/`.

Notes:

- The recording runs the whole time between start and stop. Start it right before step 5. If it has idle time, trim it with `ffmpeg -ss <start> -t <length> -i in.mp4 out.mp4`.
- Output is large (3456 by 1698) with no mouse pointer. Downscale with `-vf scale=1280:-2,fps=10`.
- An old page can disappear between runs ("No page found"). Open a new one.
- This browser did not need the private network fix.

## Method 3: Cursor IDE browser (no recording)

Tools (namespace `cursor-ide-browser`): `browser_navigate`, `browser_snapshot`, `browser_fill`, `browser_type`, `browser_click`, `browser_take_screenshot`, and `browser_cdp` for `Runtime.evaluate`.

- Login works with `browser_fill` on the refs from `browser_snapshot`, then `browser_type` for the code with `submit: true`.
- Generate the code only after clicking submit, because it expires in about 30 seconds.
- `browser_cdp` with `Runtime.evaluate` can run the page script (`awaitPromise: true`).
- Without `position`, the browser stays in the background. `position: side` or `active` is meant to reveal it.
- It needs an open IDE window to host the browser. See "Side chat behavior".

## Limits of methods 3 and 4

These cannot produce a screen recording by themselves:

- The tool list has no recorder.
- `getDisplayMedia` inside the page returns `NotSupportedError`.
- `browser_cdp` accepts `Page.startScreencast`, but the frames come back as events and the tool cannot return them. Call `Page.stopScreencast` after trying it.
- A macOS recording needs the browser pane visible on screen. In testing, `position: side` and `position: active` did not show the pane in any window that `screencapture -l` could capture, and an off-screen window that might host it captured as a blank image.
- Screenshots joined into a slideshow are not a screen recording. Do not present them as one.

What the user can do to get a recording anyway:

1. Put the Cursor IDE window with the browser pane on screen.
2. List windows with `swift scripts/window-id.swift` (window ID, name, size, on screen).
3. Record only the pane: `screencapture -v -V <seconds> -R x,y,w,h out.mov`, or one window with `-l <windowId>`. macOS may show a screen recording permission prompt. Leave it for the user to answer.
4. Run the page script through `browser_cdp` while it records, then crop and trim with `ffmpeg`.

Without those steps, report methods 3 and 4 as "page works, recording not possible".

## Method 4: Browser subagent (no recording)

Launch a `browser-use` subagent. It drives the same IDE browser as method 3, so it shares method 3's recording limit. It also shares the browser's cookies, so it may already be signed in without needing the password.

- The subagent does not see the parent chat. Give it the URL, what to read, and a rule to stay read-only.
- Check which account it is signed in as. It can still hold a session from an earlier run, for a different account than the current `creds.json`.

Example prompt:

```text
Capability test. Use the browser tools you have (cursor-ide-browser). Read-only: do not log in, do not change data, do not click any dialog button.
1. Navigate to <URL>
2. Take a screenshot and a snapshot.
3. Report in 4 lines: which browser tools you had, whether the page loaded, which signed-in user is shown, and the value next to <label>.
```

## Method 5: Subagent + Chrome DevTools MCP

Launch a `generalPurpose` subagent. It can call the DevTools tools through `GetDynamicTools` and `CallDynamicTool`, so it can record. The parent should already have a signed-in DevTools page (method 2, steps 1 to 3) and pass its page ID.

Give the subagent these steps, in order, with no pauses between steps 3 to 5:

```text
Use namespace 'user-chrome-devtools'. Read-only demo on an already signed-in page. Do not log in and do not click any dialog button.
1. navigate_page (type url, pageId <ID>) to <URL>, then wait_for '<text>' (timeout 40000).
2. Read <work folder>/page-script.js with the Read tool. It is one async arrow function.
3. screencast_start with pageId <ID>. Do not pass filePath. Use the temp path it returns.
4. evaluate_script with pageId <ID>, waitForStableDom false, and the whole function text inline as 'function'.
5. screencast_stop with pageId <ID>.
6. cp the mp4 to <work folder>/recordings/5-subagent-chrome-devtools-mcp.mp4 and run ffprobe on it.
Final answer: which calls worked (exact errors), the script JSON, the file path, the ffprobe output.
```

Passing the whole script inline is slow for the subagent, so expect idle time at the start of the recording and trim it.

## Side chat behavior

A side chat runs beside a parent chat. It uses the same tools, with these differences found in testing:

- **Methods 1, 2 and 5 all ran from a side chat** with no extra setup.
- **The work folder is shared with the parent.** The parent may write files there while you work, such as a `creds.json` for a different account, or empty folders you did not create. Before deleting a login file, check its timestamp and the account in it. If the parent may still need it, leave it and say so. Use your own file names when both chats might write, such as `creds-side.json`.
- **Your IDE browser tools can fail while a subagent's work.** In a side chat, `browser_navigate` (also with a new tab) returned "No browser tab available" and `browser_tabs` listed nothing, while a browser subagent launched from the same chat opened a tab. Cause unknown: possibly the side chat, possibly that only the Agents window was open and no IDE window could host a browser. If it happens, report method 3 as "no tab available" and do not retry in a loop.
- **The side chat's own window does not host the browser pane.** The window titled "Cursor Agents" never showed the IDE browser, so `screencapture -l` of it gives no browser video.
- **Subagents keep old sessions.** A subagent's browser may be signed in as an earlier account. Read the account name on the page before trusting what it reports.
- Follow the current turn only. Do not resume the parent's pending work.

## Verify before reporting

- Extract a few frames and look at them: `ffmpeg -ss 5 -i out.mp4 -frames:v 1 -vf scale=640:-2 f5.png`. Build a contact sheet with `hstack` and `vstack` if there are several. All frames in a stack must have the same width.
- Confirm the recording shows every step, and that the JSON from the page script matches what is on screen.
- Report a table with these columns: method, success or failure, video if success. Give the reason for each failure.

## Cleanup

- Delete `creds.json` and `state.json`. Both hold login data. Check first that the parent chat does not need them.
- Delete any capture that shows the user's screen, such as full-window screenshots of Cursor.
- Offer to remove the test account or stored login, using the project's own tool.
- The IDE browser and the DevTools page stay signed in until someone signs out.
