# Maintaining the page

Notes for the repository owner. Visitors only need the link in the README.

## Optional: Discord alerts
1. In your Discord server, go to **channel settings → Integrations → Webhooks → New Webhook** and click **Copy Webhook URL**.
2. On GitHub, go to **Settings → Secrets and variables → Actions → New repository secret**. Name it `DISCORD_WEBHOOK_URL` and paste the URL as the value.

From then on, every real change posts something like *"📜 PoE2 patch notes updated (new hotfix: 1.0.0b): 12 new or changed lines"* with the link.

## Optional: automatic buff/nerf arrows for new lines
Without this, new or changed lines show up without arrows. You can ask Claude to tag them, or leave them as they are.
To tag them automatically, create an API key at https://platform.claude.com and add it as the repository secret `ANTHROPIC_API_KEY`. Only lines never seen before are sent, so a typical hotfix costs a few cents. Set a monthly spend limit in the Console if you want a hard cap.

## Rebuild by hand
On the **Actions** tab, open **Update patch notes page** and click **Run workflow** (tick **force** to rebuild even when nothing changed).

## How it works
- `build/build.py` reads the official Patch Notes list on pathofexile2.com. The newest "Content Update" post is the main page; newer patch-notes posts (hotfixes) appear above it, newest first.
- It rebuilds only when the notes changed. It also rebuilds once a day, so that icons, item slots and requirements that poe2db adds later fill in automatically.
- `data/` holds caches committed by the workflow: icons, item slots, requirements, and buff/nerf tags (keyed by the line's text, so they survive edits elsewhere in the post). Thanks to these, each run only asks poe2db about names it hasn't resolved yet.
- The output is `docs/index.html`: one self-contained file, which also works offline if you download it.

## Good to know
- **What needs a person.** The ascendancy tree cards (Knight, Assassin, Infiltrator) were transcribed by hand from GGG's preview images. A future patch that adds a new ascendancy shows its text, but there's no interactive tree until someone adds it to `data/ascdata.json`.
- **Unofficial data source.** The patch notes come from the website's own data feed, which isn't a public API. If GGG changes it, the build fails, the old page stays up, and GitHub emails you about the failed run.
- **Keeping the timer alive.** GitHub pauses scheduled workflows in repositories with no activity for 60 days. The bot's own commits count, but between leagues you may need to click **Enable workflow** on the Actions tab.

## Run it on your own PC
```powershell
pip install -r requirements.txt
python build/build.py --force
```
Then open `docs/index.html`.
