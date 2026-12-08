"""Optional: tag new/changed patch lines as buff / nerf / balance with Claude.

Runs only when ANTHROPIC_API_KEY is set (a GitHub Actions secret). Lines that
already have a verdict in data/verdicts.json are never sent again.

usage: python tag.py <lines.json> <data/verdicts.json>
"""
import json, os, sys, hashlib

LINES, VERD = sys.argv[1], sys.argv[2]
MODEL = os.environ.get('TAG_MODEL', 'claude-opus-5-5')
BATCH = 120

def key(x):
    return hashlib.sha1((x['card'] + '|' + ' '.join(x['text'].split())).encode('utf-8')).hexdigest()[:16]

lines = json.load(open(LINES, encoding='utf-8'))
verdicts = json.load(open(VERD, encoding='utf-8')) if os.path.exists(VERD) else {}
todo, seen = [], set()
for x in lines:
    k = key(x)
    if k not in verdicts and k not in seen:
        seen.add(k)
        todo.append((k, x))
print('  lines without a verdict:', len(todo))
if not todo:
    sys.exit(0)
if not os.environ.get('ANTHROPIC_API_KEY'):
    print('  ANTHROPIC_API_KEY not set: new lines stay without arrows until tagged')
    sys.exit(0)

import anthropic

client = anthropic.Anthropic()
RULES = """You label Path of Exile 2 patch-note lines as buff, nerf or balance, from the point of view of a player who uses that skill, support gem, unique item or ascendancy passive.
- buff: clearly stronger, easier or more convenient (more damage/area/duration of a benefit, lower cost, shorter cooldown or cast time, removed downside, added upside).
- nerf: clearly weaker (less damage, higher cost, longer cooldown/cast/attack time, smaller bonuses, added downside, removed upside).
- balance: renames, tooltip or visual-only changes, reworks with no clear direction, roughly even trade-offs, new mechanics with no before/after, bug-fix wording, gem tier moves, header lines.
"(previously X)" is the OLD value. For costs, cooldowns, cast/attack times, penalties and damage taken, smaller is better. If unsure, answer balance."""
SCHEMA = {
    "type": "object",
    "properties": {
        "labels": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "id": {"type": "string"},
                    "label": {"type": "string", "enum": ["buff", "nerf", "balance"]},
                },
                "required": ["id", "label"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["labels"],
    "additionalProperties": False,
}

done = 0
for i in range(0, len(todo), BATCH):
    chunk = todo[i:i + BATCH]
    listing = '\n'.join('%s | %s | %s' % (k, x['card'], ' '.join(x['text'].split())) for k, x in chunk)
    try:
        resp = client.beta.messages.create(
            model=MODEL,
            max_tokens=16000,
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
            system=RULES,
            output_config={"effort": "medium", "format": {"type": "json_schema", "schema": SCHEMA}},
            messages=[{"role": "user", "content": "Label every line. Format: id | card | text\n\n" + listing}],
        )
    except anthropic.RateLimitError:
        print('  rate limited; remaining lines will be tried next run')
        break
    except anthropic.APIStatusError as e:
        print('  API error %s: %s' % (e.status_code, e.message))
        break
    except anthropic.APIConnectionError:
        print('  network error talking to the API; will retry next run')
        break
    except Exception as e:  # never let optional tagging break the page build
        print('  tagging skipped this run:', type(e).__name__, e)
        break
    if resp.stop_reason == 'refusal':
        print('  batch declined; skipped')
        continue
    text = next((b.text for b in resp.content if b.type == 'text'), '')
    try:
        labels = json.loads(text)['labels']
    except (ValueError, KeyError):
        print('  could not read the answer for one batch; will retry next run')
        continue
    valid = {k for k, _ in chunk}
    for item in labels:
        if item.get('id') in valid and item.get('label') in ('buff', 'nerf', 'balance'):
            verdicts[item['id']] = item['label']
            done += 1

json.dump(verdicts, open(VERD, 'w', encoding='utf-8'), indent=0, sort_keys=True)
print('  tagged', done, 'lines')
