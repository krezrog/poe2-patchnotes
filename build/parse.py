"""Parse the PoE2 patch-notes ProseMirror JSON into a structured model.

usage: python parse.py post.json model.json
"""
import json, re, sys, html

SRC, OUT = sys.argv[1], sys.argv[2]
doc = json.load(open(SRC, encoding='utf-8'))['data']

# --------------------------------------------------------------- inline text
def esc(s):
    return html.escape(s, quote=False)

def plain(n):
    if n['type'] == 'text':
        return n['text']
    if n['type'] == 'hardBreak':
        return '\n'
    return ''.join(plain(c) for c in n.get('content') or [])

def inline_html(n):
    """Render a paragraph/heading's inline content to (limited) HTML."""
    out = []
    for c in n.get('content') or []:
        if c['type'] == 'hardBreak':
            out.append('<br>'); continue
        if c['type'] != 'text':
            out.append(esc(plain(c))); continue
        t = esc(c['text'])
        for m in c.get('marks') or []:
            if m['type'] == 'bold':
                t = '<b>' + t + '</b>'
            elif m['type'] == 'italic':
                t = '<i>' + t + '</i>'
            elif m['type'] == 'link':
                href = (m.get('attrs') or {}).get('href') or ''
                if href.startswith('http'):
                    t = '<a href="%s" target="_blank" rel="noopener">%s</a>' % (html.escape(href), t)
        out.append(t)
    return ''.join(out).strip()

# ----------------------------------------------------------- classification
NEW_RE = re.compile(r'^New ((?:[A-Za-z]+ )*?(?:Skill|Support|Lineage Support|Unique item|Persistent Skill)):\s*(.+?)\.?\s*$', re.I)
UNI_RE = re.compile(r'^(Reworked|Rebalanced) Unique item:\s*(.+?)\.?\s*$', re.I)
NAMED_RE = re.compile(r'^([A-Z][A-Za-z\'’\- ,]{1,44}?):\s+(\S.*)$', re.S)
BAD_LEAD = ('The ', 'A ', 'An ', 'All ', 'Fixed', 'Note', 'Updates', 'Added', 'This', 'These', 'Some', 'Most', 'Many', 'If ', 'In ', 'Now ', 'For ')

def named_split(text):
    m = NAMED_RE.match(text)
    if not m:
        return None
    name = m.group(1).strip()
    if name.startswith(BAD_LEAD) or len(name.split()) > 6 or name in ('Grants Skill',):
        return None
    if name.lower().startswith('new ') or name.lower().endswith(' unique item'):
        return None
    return name, m.group(2)

def split_html_after_colon(h):
    """Drop the 'Name: ' prefix from an html string (prefix is plain text)."""
    i = h.find(':')
    return h[i + 1:].strip()

SENT_RE = re.compile(r'(?<=[a-z0-9%)\]"”])\.\s+(?=[A-Z"“(])')

def sentences(h):
    """Split a long change line into Dota-like one-sentence bullets."""
    parts = [p.strip() for p in SENT_RE.split(h) if p.strip()]
    return [p if p.endswith(('.', '!', '?', ':', ')')) or p.endswith('</b>') else p + '.' for p in parts]

# ------------------------------------------------------------------- walk
names = {}  # name -> kind hint

def note(name, kind):
    names.setdefault(name, kind)

def li_parts(li):
    paras = [c for c in li.get('content') or [] if c['type'] == 'paragraph']
    lists = [c for c in li.get('content') or [] if c['type'] == 'bulletList']
    h = '<br>'.join(inline_html(p) for p in paras)
    t = '\n'.join(plain(p) for p in paras).strip()
    return h, t, lists

def list_items(bl):
    """Generic nested bullets; named sub-items get an inline icon later."""
    items = []
    for li in bl.get('content') or []:
        h, t, lists = li_parts(li)
        item = {'html': h}
        ns = named_split(t)
        if ns:
            item['name'] = ns[0]
            item['html'] = split_html_after_colon(h)
            note(ns[0], 'any')
        kids = []
        for sub in lists:
            kids.extend(list_items(sub))
        if kids:
            item['kids'] = kids
        items.append(item)
    return items

ASC_RULES = [
    re.compile(r'Added a new (?:multi-choice )?Ascendancy Passive Skill,? ([^,.]+?)(?:,|\.| which)'),
    re.compile(r'(?:granted by (?:the )?|from the )([A-Z.][^()]*?) (?:Ascendancy Passive Skill|Ascendancy Skill|Notable)'),
    re.compile(r'allocating (The [A-Z][^()]*?) Ascendancy Passive Skill'),
    re.compile(r'^The ([A-Z.][^()]*?) (?:Ascendancy Passive Skills?|Notable Passive Skill|Notable)\b'),
    re.compile(r'^The ([A-Z][\w\'’ ]+?) Skill \('),
    re.compile(r'^(Primal Bounty) now'),
]

def asc_name(t):
    for r in ASC_RULES:
        m = r.search(t)
        if m:
            n = m.group(1).strip()
            if 2 < len(n) <= 60 and n.lower() != 'the':
                return n
    return None

def asc_tag(t):
    tl = t.lower()
    if tl.startswith('added a new'): return 'New'
    if 'have been removed' in tl or 'has been removed' in tl: return 'Removed'
    if 'reworked' in tl: return 'Reworked'
    return None

def asc_shorten(t_html, name):
    for pre in ('The %s Ascendancy Passive Skill ' % name, 'The %s Notable Passive Skill ' % name):
        if t_html.startswith(pre):
            rest = t_html[len(pre):]
            if rest.startswith(('and ', 'revealed ')):
                return t_html
            return rest[:1].upper() + rest[1:]
    return t_html

def asc_blocks(li, h, t, kids, blocks):
    name = asc_name(t)
    if name is None:
        # continuation of a card whose text ended with a colon
        last = blocks[-1] if blocks else None
        if last and last['t'] == 'ent' and last.get('open') and (last['open'] == ':' or t.startswith('The Ancestral')):
            last['lines'].append({'html': h, **({'kids': kids} if kids else {})})
            return
        item = {'html': h}
        if kids: item['kids'] = kids
        if blocks and blocks[-1]['t'] == 'ul':
            blocks[-1]['items'].append(item)
        else:
            blocks.append({'t': 'ul', 'items': [item]})
        return
    line = {'html': asc_shorten(h, name)}
    if kids: line['kids'] = kids
    for b in blocks:
        if b['t'] == 'ent' and b['name'] == name:
            b['lines'].append(line)
            b['tag'] = b['tag'] or asc_tag(t)
            card = b
            break
    else:
        card = {'t': 'ent', 'name': name, 'tag': asc_tag(t), 'lines': [line], 'kind': 'asc'}
        blocks.append(card)
    for b in blocks:
        b.pop('open', None)
    tl = t.rstrip().lower()
    card['open'] = None if kids else (':' if tl.endswith(':') else 'ae' if tl.endswith('additional effects.') else None)

def blocks_from_list(bl, blocks, ctx):
    """Turn one top-level bulletList into typed blocks, appended to blocks."""
    for li in bl.get('content') or []:
        h, t, lists = li_parts(li)
        kids = []
        for sub_ in lists:
            kids.extend(list_items(sub_))

        m = re.match(r'^New Ascendancy: The (.+?)\.?$', t)
        if m:
            blocks.append({'t': 'ascnew', 'name': m.group(1).strip()})
            continue

        if ctx == 'Ascendancy Changes' and sub is not None and not named_split(t):
            asc_blocks(li, h, t, kids, blocks)
            continue
        if ctx == 'Ascendancy Changes' and sub is not None:
            for b in blocks:
                b.pop('open', None)

        m = NEW_RE.match(t)
        if m and not kids:
            kind, name = m.group(1), m.group(2).strip().rstrip('.')
            prev = re.search(r'\(previously ([^)]+)\)', name)
            extra = None
            if '. ' in name:
                name, extra = name.split('. ', 1)
                name = name.split(',')[0].strip()
            if prev:
                extra = 'previously ' + prev.group(1)
                name = name[:prev.start()].strip().rstrip('.')
            note(name, kind)
            if blocks and blocks[-1]['t'] == 'new':
                blocks[-1]['items'].append({'name': name, 'kind': kind, 'extra': extra})
            else:
                blocks.append({'t': 'new', 'items': [{'name': name, 'kind': kind, 'extra': extra}]})
            continue

        m = UNI_RE.match(t)
        if m:
            name = m.group(2).strip().rstrip('.')
            note(name, 'Unique item')
            lines = []
            for k in kids:
                lines.append(k)
            blocks.append({'t': 'ent', 'name': name, 'tag': m.group(1).capitalize(),
                           'lines': lines, 'kind': 'unique'})
            continue

        ns = named_split(t)
        if ns:
            name, _ = ns
            body = split_html_after_colon(h)
            note(name, 'any')
            lines = [{'html': s} for s in sentences(body)]
            if kids:
                lines[-1]['kids'] = kids
            # merge into an existing card with the same name in this subsection
            for b in blocks:
                if b['t'] == 'ent' and b['name'] == name:
                    b['lines'].extend(lines)
                    break
            else:
                blocks.append({'t': 'ent', 'name': name, 'tag': None, 'lines': lines, 'kind': 'skill'})
            continue

        item = {'html': h}
        if kids:
            item['kids'] = kids
        imgs = [(c.get('attrs') or {}).get('src', '').strip() for c in li.get('content') or [] if c['type'] == 'image']
        if imgs:
            item['imgs'] = imgs
        if blocks and blocks[-1]['t'] == 'ul':
            blocks[-1]['items'].append(item)
        else:
            blocks.append({'t': 'ul', 'items': [item]})

sections = []
cur = None
sub = None

def target():
    return (sub or cur)['blocks']

def walk(nodes, in_spoiler=False):
    global cur, sub
    for n in nodes:
        t = n['type']
        if t == 'heading':
            lvl = n['attrs']['level']
            title = plain(n).strip()
            if lvl == 1:
                continue
            if lvl == 2:
                cur = {'title': title, 'blocks': [], 'subs': []}
                sections.append(cur)
                sub = None
            else:
                sub = {'title': title, 'blocks': []}
                cur['subs'].append(sub)
        elif t == 'paragraph':
            for c in n.get('content') or []:
                if c['type'] == 'image' and cur is not None:
                    src = (c.get('attrs') or {}).get('src', '').strip()
                    tb = target()
                    if tb and tb[-1]['t'] == 'imgs':
                        tb[-1]['srcs'].append(src)
                    else:
                        tb.append({'t': 'imgs', 'srcs': [src]})
            h = inline_html(n)
            if not h:
                continue
            if cur is None:
                intro.append(h)
            else:
                target().append({'t': 'p', 'html': h})
        elif t == 'bulletList':
            blocks_from_list(n, target(), cur['title'])
        elif t == 'image':
            src = (n.get('attrs') or {}).get('src', '').strip()
            target().append({'t': 'img', 'src': src})
        elif t == 'spoiler':
            # spoiler content: render inline as a collapsible group in current target
            holder = {'t': 'spoiler', 'blocks': []}
            target().append(holder)
            saved_cur, saved_sub = cur, sub
            cur, sub = {'title': '', 'blocks': holder['blocks'], 'subs': []}, None
            walk(n.get('content') or [], True)
            cur, sub = saved_cur, saved_sub
        else:
            walk(n.get('content') or [], in_spoiler)

intro = []
walk(doc['content']['content'])

# ---------------------------------------------- ids for buff/nerf classification
export = []
def tag_lines(items, sec, card, depth=0):
    for it in items:
        it['id'] = 'L%04d' % len(export)
        txt = re.sub(r'<[^>]+>', '', it['html'])
        export.append({'id': it['id'], 'section': sec, 'card': (it.get('name') or card),
                       'text': html.unescape(txt), 'nested_under': card if depth else None})
        if it.get('kids'):
            tag_lines(it['kids'], sec, it.get('name') or card, depth + 1)

def walk_blocks(blocks, sec):
    for b in blocks:
        b.pop('open', None)
        if b['t'] == 'ent':
            tag_lines(b['lines'], sec, b['name'])
        elif b['t'] == 'spoiler':
            walk_blocks(b['blocks'], sec)

for s in sections:
    walk_blocks(s['blocks'], s['title'])
    for x in s['subs']:
        walk_blocks(x['blocks'], s['title'] + ' / ' + x['title'])
json.dump(export, open(OUT.replace('model.json', 'lines.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
print('classifiable lines', len(export))

model = {
    'title': plain(doc['content']['content'][0]).strip(),
    'date': doc['createTime'],
    'intro': intro,
    'sections': sections,
    'names': names,
}
json.dump(model, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

# report
cnt = {}
for s in sections:
    for b in s['blocks'] + [b for x in s['subs'] for b in x['blocks']]:
        cnt[b['t']] = cnt.get(b['t'], 0) + 1
print('sections', len(sections), cnt, 'names', len(names))
