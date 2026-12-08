# PoE2 patch notes: the readable edition

A Dota-style page for the official Path of Exile 2 patch notes. It has skill and item icons, buff/nerf arrows, interactive ascendancy trees, uniques grouped by slot, and search.

A GitHub Action checks the official patch notes every 3 hours. When they change (an edit, or a new hotfix post), it rebuilds the page, publishes it on GitHub Pages and can post a Discord alert. Everything here is free.

## One-time setup (about 10 minutes)

### 1. Put this folder on GitHub
1. Create a free account at https://github.com if you don't have one.
2. Install **GitHub Desktop** (free, no commands needed) from https://desktop.github.com and sign in.
3. In GitHub Desktop, choose **File → Add local repository…** and pick this `poe2-patchnotes` folder. When it says the folder isn't a repository yet, click **create a repository**; the name and settings it suggests are fine.
4. Type a summary such as `First version`, click **Commit to main**, then click **Publish repository**. **Untick "Keep this code private"**, because GitHub Pages is free only for public repositories.

*Without installing anything:* on github.com click **New repository** (Public, empty) → **uploading an existing file**. Drag in everything inside this folder, including the `.github` folder, then click **Commit changes**.

### 2. Turn on GitHub Pages
In the repository, go to **Settings → Pages → Build and deployment → Source** and choose **GitHub Actions**.

### 3. Run it once
Go to the **Actions** tab. If asked, enable workflows. Then open **Update patch notes page**, click **Run workflow**, tick **force** and click the green button.
After about 2 minutes the page is live at:

`https://YOURNAME.github.io/poe2-patchnotes/`

Share that link with your friends. It stays the same forever.

### 4. Optional: Discord alerts
1. In your Discord server, go to **channel settings → Integrations → Webhooks → New Webhook** and click **Copy Webhook URL**.
2. On GitHub, go to **Settings → Secrets and variables → Actions → New repository secret**. Name it `DISCORD_WEBHOOK_URL` and paste the URL as the value.

From then on, every real change posts something like *"📜 PoE2 patch notes updated (new hotfix: 1.0.0b): 12 new or changed lines"* with the link.

### 5. Optional: automatic buff/nerf arrows for new lines
Without this, new or changed lines show up without arrows. You can ask Claude to tag them, or leave them as they are.
To tag them automatically, create an API key at https://platform.claude.com and add it as the repository secret `ANTHROPIC_API_KEY`. Only lines never seen before are sent, so a typical hotfix costs a few cents. Set a monthly spend limit in the Console if you want a hard cap.

## How it works
- `build/build.py` reads the official Patch Notes list on pathofexile2.com. The newest "Content Update" post is the main page; newer patch-notes posts (hotfixes) appear above it, newest first.
- It rebuilds only when the notes changed. It also rebuilds once a day, so that icons and item slots that poe2db adds later (most 1.0 uniques are still unknown) fill in automatically.
- `data/` holds caches committed by the workflow: icons, item slots, and buff/nerf tags (keyed by the line's text, so they survive edits elsewhere in the post). Thanks to these, each run only asks poe2db about names it hasn't resolved yet.
- The output is `docs/index.html`: one self-contained file, which also works offline if you download it.

## Good to know
- **What needs a person.** The ascendancy tree cards (Knight, Assassin, Infiltrator) were transcribed by hand from GGG's preview images. A future patch that adds a new ascendancy shows its text, but there's no interactive tree until someone adds it to `data/ascdata.json`.
- **Unofficial data source.** The patch notes come from the website's own data feed, which isn't a public API. If GGG changes it, the build fails, the old page stays up, and GitHub emails you about the failed run.
- **Keeping the timer alive.** GitHub pauses scheduled workflows in repositories with no activity for 60 days. The bot's own commits count, but between leagues you may need to click **Enable workflow** on the Actions tab.
- **Fan project.** This page isn't affiliated with Grinding Gear Games. Content is © GGG; icons come from poe2db.tw; links go to poe2wiki.net.

## Run it on your own PC
```powershell
pip install -r requirements.txt
python build/build.py --force
```
Then open `docs/index.html`.
