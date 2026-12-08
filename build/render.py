"""Render model + icons into one self-contained, offline HTML file.

usage: python render.py model.json icons.json rawdir out.html
"""
import json, re, sys, html, os, io, base64, hashlib, urllib.request
from datetime import datetime, timezone
from PIL import Image

model = json.load(open(sys.argv[1], encoding='utf-8'))
icons = json.load(open(sys.argv[2], encoding='utf-8'))
RAW, OUT = sys.argv[3], sys.argv[4]
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130 Safari/537.36'
E = lambda s: html.escape(s or '', quote=True)

# ------------------------------------------------------------ text styling
TAG_SPLIT = re.compile(r'(<[^>]+>)')
PREV_RE = re.compile(r'\((previously|from|was)\b([^()]*(?:\([^()]*\)[^()]*)*)\)', re.I)
NUM_RE = re.compile(r'(?<![\w#&;])([+\-−]?\d[\d,]*(?:\.\d+)?(?:\s?[-–—]\s?[+\-]?\d[\d,]*(?:\.\d+)?)?\s?%?)(?![\w;])')

def on_text(h, fn):
    return ''.join(p if p.startswith('<') else fn(p) for p in TAG_SPLIT.split(h))

def deco(h):
    h = on_text(h, lambda t: PREV_RE.sub(lambda m: '<span class="prev">(' + m.group(1) + m.group(2) + ')</span>', t))
    h = on_text(h, lambda t: NUM_RE.sub(r'<span class="n">\1</span>', t))
    return h

# ------------------------------------------------------------- icons
def initials(name):
    w = [x for x in re.split(r'[\s\-]+', re.sub(r"[^A-Za-z \-]", '', name)) if x and x.lower() not in ('of', 'the', 'and')]
    return (''.join(x[0] for x in w[:2]) or name[:1]).upper()

def icon(name, kind, size='lg'):
    ic = icons.get(name)
    if ic:
        col = ' g-' + ic['color'] if ic.get('color') else ''
        return '<span class="ic %s %s%s"><img src="%s" alt="" loading="lazy"></span>' % (size, ic['shape'], col, ic['uri'])
    k = kind.lower()
    cls = 'unique' if 'unique' in k else 'support' if 'support' in k else 'skill'
    return '<span class="ic %s ph ph-%s" title="Icon not yet available"><i>%s</i></span>' % (size, cls, E(initials(name)))

def ext_image(src):
    """Embed a news image (shrunk) as a data URI."""
    fn = os.path.join(RAW, hashlib.md5(src.encode()).hexdigest() + '.news')
    if not os.path.exists(fn):
        req = urllib.request.Request(src.replace(' ', '%20'), headers={'User-Agent': UA})
        open(fn, 'wb').write(urllib.request.urlopen(req, timeout=60).read())
    im = Image.open(fn).convert('RGB')
    im.thumbnail((1000, 1000), Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, 'WEBP', quality=72, method=6)
    return 'data:image/webp;base64,' + base64.b64encode(buf.getvalue()).decode()

# ------------------------------------------------------------- blocks
def kind_for(section):
    s = section.lower()
    if 'unique' in s: return 'unique'
    if 'support' in s: return 'support'
    return 'skill'

# ---------------------------------------------------- extra data sources
SRC = os.path.dirname(os.path.abspath(sys.argv[1]))
def jload(p, default):
    try:
        return json.load(open(p, encoding='utf-8'))
    except Exception:
        return default
TREES = jload(os.path.join(SRC, 'treeassets.json'), {})
ASCD = jload(os.path.join(SRC, 'ascdata.json'), {})
ASCI = jload(os.path.join(SRC, 'ascicons.json'), {})
VERD = {}
for i in range(1, 9):
    VERD.update(jload(os.path.join(SRC, '..', 'classify', 'out%d.json' % i), {}))
print('verdicts loaded', len(VERD))
ASC_KEY = {'Witch Hunter': 'Witchhunter'}
CUR_ASC = [None]   # ascendancy subsection being rendered

def collect(items, acc):
    for it in items:
        v = VERD.get(it.get('id'))
        if v: acc[v] = acc.get(v, 0) + 1
        if it.get('kids'): collect(it['kids'], acc)
    return acc

VLABEL = {'buff': 'BUFF', 'nerf': 'NERF', 'balance': 'BALANCE'}
def verdict_pills(acc):
    b, n = acc.get('buff', 0), acc.get('nerf', 0)
    if not acc:
        return '', ''
    if b and n:
        return ('<span class="vp v-buff">BUFF</span><span class="vp v-nerf">NERF</span>', 'buff nerf')
    if b:
        return '<span class="vp v-buff">BUFF</span>', 'buff'
    if n:
        return '<span class="vp v-nerf">NERF</span>', 'nerf'
    return '<span class="vp v-balance">BALANCE</span>', 'balance'

REQS = jload(os.path.join(SRC, 'reqs.json'), {})
ATTR = {'Str': 'a-str', 'Dex': 'a-dex', 'Int': 'a-int'}

def req_html(name, lines=None):
    """Small 'Requires Level 52 · 31 Str · 31 Dex' line for a unique (poe2db item page,
    with the level overridden when the patch text states a new level requirement)."""
    rec = REQS.get(name) or {}
    req = rec.get('req', '')
    texts = [re.sub(r'<[^>]+>', '', ln.get('html', '')) for ln in lines or []]
    # older (pre-1.0) poe2db data is wrong once the patch moves the unique to another base
    if req and not rec.get('current') and any('found on the' in t and ' base' in t for t in texts):
        req = ''
    for t in texts:
        m = re.search(r'level requirement of (\d+)', t)
        if m:
            req = re.sub(r'^Level \d+', 'Level ' + m.group(1), req) if req else 'Level ' + m.group(1)
            break
    if not req:
        return ''
    parts = []
    for p in req.split(', '):
        m = re.match(r'(\d+) (Str|Dex|Int)$', p)
        parts.append('<span class="%s">%s</span>' % (ATTR[m.group(2)], E(p)) if m else
                     '<span class="a-lvl">%s</span>' % E(p.replace('Level', 'Lv')))
    return '<div class="req">%s</div>' % ' · '.join(parts)

def wiki(name):
    import urllib.parse
    return 'https://www.poe2wiki.net/wiki/' + urllib.parse.quote(name.replace(' ', '_'), safe="_'(),!")

# Standard-league-only notes ("Existing items ...", Divine Orb updates) are dropped.
EXIST_KEY = re.compile(r'existing (?:items?|versions?)|divine orb', re.I)
EXIST_CLAUSE = re.compile(r',\s*(?:and\s+)?(?:this|these changes?) (?:change )?(?:affects|does not affect|do not affect) existing (?:items|versions of this unique)', re.I)
SPLIT = re.compile(r'(?<=[.!?)])\s+(?=[A-Z(<])')

def strip_existing(h):
    h = EXIST_CLAUSE.sub('', h)
    parts = [p for p in SPLIT.split(h) if not EXIST_KEY.search(p)]
    return ' '.join(parts).strip()

def li_html(items):
    out = ['<ul class="bl">']
    for it in items:
        it = dict(it, html=strip_existing(it['html']))
        if not re.sub(r'<[^>]+>|\s', '', it['html']) and not it.get('kids') and not it.get('name'):
            continue
        lead = ''
        if it.get('name'):
            lead = '%s<b class="inl">%s:</b> ' % (icon(it['name'], 'skill', 'sm'), E(it['name']))
        v = VERD.get(it.get('id'))
        cls = ' class="lv-%s" title="%s"' % (v, VLABEL[v].capitalize()) if v else ''
        out.append('<li%s>' % cls + lead + deco(it['html']))
        if it.get('imgs'):
            figs = []
            for src in it['imgs']:
                try:
                    figs.append('<img src="%s" alt="" loading="lazy">' % ext_image(src))
                except Exception as e:
                    print('  image skipped', src, e)
            out.append('<div class="shots">%s</div>' % ''.join(figs))
        if it.get('kids'):
            out.append(li_html(it['kids']))
        out.append('</li>')
    out.append('</ul>')
    return ''.join(out)

def skill_box(sk):
    meta = ''.join('<div>%s</div>' % deco(E(m)) for m in sk.get('meta', []))
    stats = ''.join('<li>%s</li>' % deco(E(s)) for s in sk.get('stats', []))
    tags = '<div class="sk-tags">%s</div>' % E(sk['tags']) if sk.get('tags') else ''
    return ('<details class="skbox"><summary><span class="sk-k">%s</span> %s</summary>'
            '<div class="sk-in">%s<div class="sk-meta">%s</div><p class="sk-desc">%s</p><ul class="bl">%s</ul></div></details>'
            % (E(sk.get('type') or 'Skill'), E(sk['name']), tags, meta, deco(E(sk.get('desc', ''))), stats))

def asc_tree_html(name):
    tid = 'asc-' + re.sub(r'[^a-z]+', '-', name.lower())
    d, tr = ASCD.get(name), TREES.get(name)
    if not d or not tr:
        return ('<div class="asctree none" id="%s"><div class="ath"><span class="ath-new">NEW ASCENDANCY</span>'
                '<h3>The %s</h3></div><p class="para">The patch notes include no passive-tree preview for this ascendancy yet.</p></div>'
                % (tid, E(name)))
    nodes_html, cards = [], []
    for i, (n, a) in enumerate(zip(d['nodes'], tr['nodes'])):
        nodes_html.append('<button class="nd%s" data-n="%d" style="left:%s%%;top:%s%%" aria-label="%s"><img src="%s" alt=""><span>%s</span></button>'
                          % (' ch' if n.get('choice') else '', i, a['px'], a['py'], E(n['name']), a['icon'], E(n['name'])))
        stats = ''.join('<li>%s</li>' % deco(E(s)) for s in n.get('stats', []))
        opts = ''
        if n.get('options'):
            opts = '<ol class="opts">%s</ol>' % ''.join('<li>%s</li>' % deco(E(o)) for o in n['options'])
        flav = '<p class="flav">%s</p>' % E(n['flavor']) if n.get('flavor') else ''
        sks = ''.join(skill_box(s) for s in ([n['skill']] if n.get('skill') else []) + n.get('skills', []))
        kws = ''.join('<details class="kw"><summary>Keyword: %s</summary><p>%s</p>%s</details>'
                      % (E(k['name']), deco(E(k['text'])),
                         '<ul class="bl">%s</ul>' % ''.join('<li>%s</li>' % deco(E(x)) for x in k['list']) if k.get('list') else '')
                      for k in n.get('keywords', []))
        badge = '<span class="tag t-choice">CHOOSE ONE</span>' if n.get('choice') else ''
        cards.append('<div class="anode ent-s" data-n="%d"><span class="ic lg node"><img src="%s" alt=""></span>'
                     '<div class="eb"><h4>%s%s</h4><ul class="bl">%s</ul>%s%s%s%s</div></div>'
                     % (i, a['icon'], E(n['name']), badge, stats, opts, flav, sks, kws))
    sx, sy = tr['start']
    return ('<div class="asctree" id="%s"><div class="ath"><span class="ath-new">NEW ASCENDANCY · %s</span><h3>The %s</h3>'
            '<span class="ath-hint">Hover a passive to see where it sits on the tree (tap on mobile). '
            'Paths start at the ◆ marker.</span></div>'
            '<div class="atg"><div class="tcol"><div class="tbox" style="aspect-ratio:1/%s;--nw:%s%%"><img src="%s" alt="%s ascendancy tree">'
            '<i class="st" style="left:%s%%;top:%s%%"></i>%s</div></div><div class="acards">%s</div></div></div>'
            % (tid, E(d['class']), E(name), tr['ratio'], tr.get('nw', 6), tr['tree'], E(name), sx, sy, ''.join(nodes_html), ''.join(cards)))

def asc_hero(title):
    key = ASC_KEY.get(title, title)
    rec = ASCI.get(key) or {}
    por = '<img src="%s" alt="">' % rec['portrait'] if rec.get('portrait') else '<i>%s</i>' % E(initials(title))
    return '<div class="ahero"><span class="apor">%s</span><h3>%s</h3></div>' % (por, E(title))

def render_blocks(blocks, section):
    out = []
    for b in blocks:
        t = b['t']
        if t == 'p':
            out.append('<p class="para">%s</p>' % deco(b['html']))
        elif t == 'img':
            try:
                out.append('<figure class="shot"><img src="%s" alt="" loading="lazy"></figure>' % ext_image(b['src']))
            except Exception as e:
                print('  image skipped', b['src'], e)
        elif t == 'imgs' and any(k in ''.join(b['srcs']) for k in TREES):
            pass  # replaced by the interactive tree
        elif t == 'imgs':
            figs = []
            for src in b['srcs']:
                try:
                    figs.append('<img src="%s" alt="Ascendancy preview" loading="lazy" title="Click to enlarge">' % ext_image(src))
                except Exception as e:
                    print('  image skipped', src, e)
            out.append('<figure class="shot shots">%s</figure>' % ''.join(figs))
        elif t == 'ul':
            out.append('<div class="general">%s</div>' % li_html(b['items']))
        elif t == 'new':
            tiles = []
            for it in b['items']:
                kind = it['kind']
                label = it.get('label') or re.sub(r'\bitem\b', '', kind, flags=re.I).strip()
                extra = '<em>%s</em>' % E(it['extra']) if it.get('extra') else ''
                rq = req_html(it['name']) if 'unique' in kind.lower() else ''
                tiles.append('<a class="tile ent-s" href="%s" target="_blank" rel="noopener" title="Open on poe2wiki">%s<div class="tn">%s</div><div class="tk">%s</div>%s%s</a>'
                             % (wiki(it['name']), icon(it['name'], kind, 'xl'), E(it['name']), E(label), rq, extra))
            out.append('<div class="newgrid">%s</div>' % ''.join(tiles))
        elif t == 'ent':
            kind = 'unique' if b.get('kind') == 'unique' else kind_for(section)
            tag = '<span class="tag t-%s">%s</span>' % (b['tag'].lower(), b['tag']) if b.get('tag') else ''
            pills, vcls = verdict_pills(collect(b['lines'], {}))
            for k in vcls.split():
                if k in ('buff', 'nerf'): stats['v_' + k] += 1
            body = li_html(b['lines'])
            ic = None
            if b.get('kind') == 'asc' or CUR_ASC[0]:
                pas = ASCI.get(ASC_KEY.get(CUR_ASC[0], CUR_ASC[0]) or '', {}).get('passives', {})
                if b['name'] in pas and b['name'] not in icons:
                    ic = '<span class="ic lg pas"><img src="%s" alt="" loading="lazy"></span>' % pas[b['name']]
            if ic is None:
                ic = icon(b['name'], 'skill' if b.get('kind') == 'asc' else kind, 'lg')
            href = wiki(b['name'])
            out.append('<div class="ent ent-s" data-v="%s"><a class="icl" href="%s" target="_blank" rel="noopener" title="Open %s on poe2wiki">%s</a>'
                       '<div class="eb"><h4><a class="wl" href="%s" target="_blank" rel="noopener">%s</a></h4>%s%s</div></div>'
                       % (vcls, href, E(b['name']), ic, href, E(b['name']),
                          req_html(b['name'], b['lines']) if kind == 'unique' else '', body))
        elif t == 'ascnew':
            out.append(asc_tree_html(b['name']))
        elif t == 'spoiler':
            out.append('<details class="spoiler"><summary>Show updates</summary>%s</details>'
                       % render_blocks(b['blocks'], section))
    return ''.join(out)

def slugify(s):
    s = re.sub(r'[^a-z0-9]+', '-', s.lower()).strip('-')
    return ('s-' + s) if s[:1].isdigit() else s

# ------------------------------------------------ uniques grouped by slot
SLOTS = jload(os.path.join(SRC, 'slots.json'), {})
SLOT_FIX = {'blueflamebracers': 'Gloves'}
WEAPONS = {'Two Hand Swords', 'One Hand Swords', 'Two Hand Maces', 'One Hand Maces', 'Two Hand Axes', 'One Hand Axes',
           'Quarterstaves', 'Crossbows', 'Bows', 'Wands', 'Staves', 'Sceptres', 'Spears', 'Talismans', 'Daggers',
           'Claws', 'Flails', 'Traps'}
GROUPS = ['Weapons', 'Off-hands', 'Helmets', 'Body Armours', 'Gloves', 'Boots', 'Belts', 'Amulets', 'Rings', 'Jewels',
          'Flasks & Charms', 'Other', 'Slot not known yet']
SINGULAR = {'Staves': 'Staff', 'Quarterstaves': 'Quarterstaff', 'Foci': 'Focus', 'Gloves': 'Gloves', 'Boots': 'Boots',
            'Body Armours': 'Body Armour'}
BASE_KW = [(r'Belt|Sash|Girdle', 'Belts'), (r'Shoes|Boots|Greaves|Sandals|Slippers|Treads', 'Boots'),
           (r'Wraps|Gloves|Gauntlets|Mitts|Bracers|Bracelets', 'Gloves'),
           (r'Platemail|Armour|Jacket|Vest|Coat|Robe|Garb|Raiment|Cuirass|Mail|Plate|Tunic', 'Body Armours'),
           (r'Hood|Helm|Cap|Crown|Circlet|Mask|Greathelm', 'Helmets')]

def unorm(s):
    return re.sub(r'[^a-z0-9]', '', s.lower().replace('’', "'"))

def slot_cls(name, lines=None):
    # patch text moving the unique to another base wins
    for ln in lines or []:
        m = re.search(r'found on the ([A-Z][\w\' ]+?) base', re.sub(r'<[^>]+>', '', ln.get('html', '')))
        if m:
            for pat, cl in BASE_KW:
                if re.search(pat, m.group(1)):
                    return cl
    k = unorm(name)
    for cand in (k, 'the' + k, k[3:] if k.startswith('the') else None, k.replace('s', '', 1) if "'s" in name else None):
        if cand and cand in SLOTS:
            return SLOTS[cand]['cls']
    if "'s " in name:
        alt = unorm(name.replace("'s ", ' '))
        if alt in SLOTS: return SLOTS[alt]['cls']
    return SLOT_FIX.get(k)

def group_of(cls):
    if not cls: return 'Slot not known yet'
    if cls in WEAPONS: return 'Weapons'
    if cls in ('Shields', 'Bucklers', 'Foci', 'Quivers'): return 'Off-hands'
    if cls in ('Charms', 'Life Flasks', 'Mana Flasks'): return 'Flasks & Charms'
    if cls in GROUPS: return cls
    return 'Other'

def singular(cls):
    if not cls: return 'Unique'
    return SINGULAR.get(cls, cls[:-1] if cls.endswith('s') else cls)

for s in model['sections']:
    if s['title'].replace('**', '') != 'Unique Items':
        continue
    intro, new_g, chg_g, other = [], {}, {}, []
    for b in s['blocks']:
        if b['t'] == 'p':
            intro.append(b)
        elif b['t'] == 'new':
            for it in b['items']:
                cl = slot_cls(it['name'])
                it['label'] = singular(cl)
                new_g.setdefault(group_of(cl), []).append(it)
        elif b['t'] == 'ent':
            chg_g.setdefault(group_of(slot_cls(b['name'], b['lines'])), []).append(b)
        else:
            other.append(b)
    subs = []
    for g in GROUPS:
        if g in new_g:
            subs.append({'title': 'New Uniques · ' + g,
                         'blocks': [{'t': 'new', 'items': sorted(new_g[g], key=lambda i: i['name'])}]})
    for g in GROUPS:
        if g in chg_g:
            subs.append({'title': 'Changed Uniques · ' + g, 'blocks': chg_g[g]})
    if other:
        subs.append({'title': 'Other Unique Notes', 'blocks': other})
    s['blocks'], s['subs'] = intro, subs + s['subs']
    print('uniques new:', {g: len(v) for g, v in new_g.items()}, 'changed:', {g: len(v) for g, v in chg_g.items()})

COLLAPSE = ('Bug Fixes',)
nav, body = [], []
stats = {'new_skill': 0, 'new_unique': 0, 'new_support': 0, 'cards': 0, 'lines': 0, 'v_buff': 0, 'v_nerf': 0}

def count(blocks):
    for b in blocks:
        if b['t'] == 'new':
            for it in b['items']:
                k = it['kind'].lower()
                key = 'new_unique' if 'unique' in k else 'new_support' if 'support' in k else 'new_skill'
                stats[key] += 1
        elif b['t'] == 'ent':
            stats['cards'] += 1

for s in model['sections']:
    title = s['title'].replace('**', '')
    sid = slugify(title)
    count(s['blocks'])
    for sub in s['subs']:
        count(sub['blocks'])
    navsubs = []
    for b in s['blocks']:
        if b['t'] == 'ascnew':
            navsubs.append(('asc-' + re.sub(r'[^a-z]+', '-', b['name'].lower()), 'The ' + b['name']))
    parts = [render_blocks(s['blocks'], title)]
    for sub in s['subs']:
        st = sub['title'].replace('Bug Fixes — ', '').replace('Bug Fixes - ', '')
        if st.lower().startswith('updated patch notes'):
            st = 'Updated Patch Notes'
        subid = sid + '--' + slugify(st)
        navsubs.append((subid, st))
        CUR_ASC[0] = st if title == 'Ascendancy Changes' else None
        inner = render_blocks(sub['blocks'], title + ' ' + st)
        CUR_ASC[0] = None
        if title == 'Ascendancy Changes':
            parts.append('<div class="sub asub" id="%s">%s%s</div>' % (subid, asc_hero(st), inner))
        elif title in COLLAPSE:
            parts.append('<details class="sub" id="%s"><summary><h3>%s</h3></summary>%s</details>' % (subid, E(st), inner))
        else:
            parts.append('<div class="sub" id="%s"><h3>%s</h3>%s</div>' % (subid, E(st), inner))
    nav.append('<div class="tg"><a class="ts" href="#%s">%s</a>%s</div>'
               % (sid, E(title), ''.join('<a class="tsub" href="#%s">%s</a>' % (i, E(t)) for i, t in navsubs)))
    body.append('<section id="%s" class="sec"><h2><span>%s</span></h2><div class="sb">%s</div></section>'
                % (sid, E(title), ''.join(parts)))

title = model['title'].replace('**', '')
m = re.match(r'Content Update ([\d.]+[a-z]?)\s*[—-]\s*(.*)', title)
ver, sub_title = (m.group(1), m.group(2)) if m else (title, '')
date = datetime.fromisoformat(model['date']).strftime('%d %B %Y').lstrip('0')
intro = ''.join('<p>%s</p>' % deco(p) for p in model['intro'])
total_lines = None

tpl = open(os.path.join(os.path.dirname(__file__), 'template.html'), encoding='utf-8').read()
page = (tpl.replace('{{VER}}', E(ver)).replace('{{SUBTITLE}}', E(sub_title)).replace('{{DATE}}', E(date))
        .replace('{{INTRO}}', intro).replace('{{NAV}}', ''.join(nav)).replace('{{BODY}}', ''.join(body))
        .replace('{{S_SKILL}}', str(stats['new_skill'])).replace('{{S_UNIQUE}}', str(stats['new_unique']))
        .replace('{{S_SUPPORT}}', str(stats['new_support'])).replace('{{S_CARDS}}', str(stats['cards']))
        .replace('{{S_BUFF}}', str(stats['v_buff'])).replace('{{S_NERF}}', str(stats['v_nerf']))
        .replace('{{UPDATED}}', datetime.now(timezone.utc).strftime('%d %b %Y, %H:%M UTC').lstrip('0')))
open(OUT, 'w', encoding='utf-8').write(page)
print('wrote', OUT, len(page.encode()), 'bytes', stats)
