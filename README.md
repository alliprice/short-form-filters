# short-form-filters

A uBlock Origin filter list that blocks YouTube Shorts, Instagram Reels and Explore, Facebook Reels, and TikTok, and hides the links, shelves and tabs that lead to them. The list is `short-form.txt`.

It needs full uBlock Origin (Firefox). Procedural filters such as `:has-text()` and `:remove()` do not work in uBlock Origin Lite or other blockers.

## Install

Subscribe by URL, so edits reach the browser without re-pasting: uBlock Origin dashboard, Filter lists, Custom, Import, paste the raw URL of `short-form.txt`, Apply changes. The list's `! Expires: 1 day` makes uBlock Origin check for a new version daily.

Without a hosted URL, paste the file into the dashboard's My filters tab and click Apply changes. That copy does not update.

## Check

`test/check.py` starts the installed Firefox with a new, empty profile, installs uBlock Origin, loads the list, and checks it against the live sites while logged out:

```bash
mkdir -p .tmp/ubo-xpi
curl -sSL -o .tmp/ubo-xpi/ublock-origin.xpi https://addons.mozilla.org/firefox/downloads/latest/ublock-origin/latest.xpi
uv run --with selenium python test/check.py .tmp/ubo-xpi/ublock-origin.xpi
```

Run it when something gets through: a failing check names the rule YouTube or Instagram has broken by changing its markup.

Logged-out pages cannot show the YouTube Home and Subscriptions shelves or anything inside Instagram and Facebook. Those rules are checked by hand in a signed-in browser.
