#!/usr/bin/env python3
"""build.py: makes a drawing's page from its words. It is run on the page's own folder, which holds content.py and
privacy.txt, and writes there artifact/index.html, artifact/img/, files.json and page.txt (the words alone, for a cold
reader):

    python3 build.py <the piece's page folder>

The look is look.css with the two palettes below; his marks and words are kept by save.js, one document per part in the
page's own database, opiniones/<part id>; pictures.js drives the switches and the lightbox and stores nothing. The page
loads nothing but its own files. content-example.py holds every kind of block. Standalone visual design review builder."""
import html, json, os, re, sys
from PIL import Image
KIT = os.path.dirname(os.path.abspath(__file__))
if len(sys.argv) != 2 or not os.path.isfile(os.path.join(sys.argv[1], 'content.py')):
    sys.exit('usage: python3 build.py <folder with content.py>')
HERE = os.path.abspath(sys.argv[1])
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
import content as C

ROOT = os.path.join(HERE, 'artifact') + '/'
IMG = ROOT + 'img/'
os.makedirs(IMG, exist_ok=True)


def part(name):
    return open(os.path.join(KIT, name), encoding='utf-8').read().rstrip('\n')


CSS, JS, JS2 = part('look.css'), part('save.js'), part('pictures.js')

# Default warm light and dark palettes; override per project as needed.
LIGHT = dict(page='#f2efe6', surface='#fbfaf5', subtle='#ede9de', code='#e8e3d5', ink='#14231b', ink2='#3a4c42', ink3='#56645c',
             line='#d9d3c4', line2='#c2baa8', amber='#7d5c16', amber_bg='#f6ead0', blue='#2f5a8a', blue_bg='#e3ebf5',
             red='#a8343f', red_bg='#f6e2e3', plum='#6d4a7c', plum_bg='#efe6f2', green='#2f6b35', green_bg='#e3f0de',
             sheet='#fdfcf7', rule='#e3e8f0', margin='#e8b9b0', grid='rgba(20,35,27,.055)', shadow='0 1px 2px rgba(20,35,27,.06), 0 8px 24px rgba(20,35,27,.06)')
DARK = dict(page='#15130f', surface='#1c1a15', subtle='#23201a', code='#2b271f', ink='#ece6d8', ink2='#cdc6b6', ink3='#a39d8f',
            line='#2e2a22', line2='#3e392f', amber='#e5b567', amber_bg='#3a3020', blue='#8cb8ec', blue_bg='#1f2c3c',
            red='#f0959a', red_bg='#3d2226', plum='#c9aee0', plum_bg='#2f2637', green='#9cc290', green_bg='#232f20',
            sheet='#1f1d17', rule='#2c2a25', margin='#5c3b37', grid='rgba(236,230,216,.045)', shadow='0 1px 2px rgba(0,0,0,.4), 0 8px 24px rgba(0,0,0,.35)')

def tokens(d, indent='  '):
    return '\n'.join('%s--%s:%s;' % (indent, k.replace('_', '-'), v) for k, v in d.items())

ID = re.compile(r'^[a-z][a-z0-9-]{0,39}$')
RESERVED = {'estado', 'luz', 'luz-x', 'luz-in', 'luz-img', 'luz-cap', 'luz-n', 'luz-prev', 'luz-next', 'yo-primero'}
seen_ids, pictures, words = set(), {}, []


def uid(kind, i):
    assert isinstance(i, str) and ID.match(i), '%s id %r: lowercase letters, digits, -, at most 40' % (kind, i)
    assert (kind, i) not in seen_ids, '%s id %r used twice' % (kind, i)
    seen_ids.add((kind, i))
    return i


def esc(s):
    return html.escape(s, quote=True)


def rich(s):
    s = esc(s)
    s = re.sub(r'\*\*(.+?)\*\*', r'<b>\1</b>', s)
    return re.sub(r'`(.+?)`', r'<code>\1</code>', s)


def picture(path):
    """Writes the picture as img/<stem>.webp (at most 2880 px wide, quality 86) and returns (name, width, height)."""
    src = path if os.path.isabs(path) else os.path.join(HERE, path)
    assert os.path.isfile(src), 'picture not found: %s' % path
    name = re.sub(r'[^a-z0-9-]+', '-', os.path.splitext(os.path.basename(src))[0].lower()).strip('-') + '.webp'
    if name in pictures:
        assert pictures[name][0] == os.path.realpath(src), 'two pictures would both be img/%s' % name
        return name, pictures[name][1], pictures[name][2]
    dst = IMG + name
    if not (os.path.isfile(dst) and os.path.getmtime(dst) >= os.path.getmtime(src)):
        im = Image.open(src)
        im = im.convert('RGBA' if im.mode in ('RGBA', 'LA', 'P') else 'RGB')
        if im.width > 2880:
            im = im.resize((2880, round(im.height * 2880 / im.width)), Image.LANCZOS)
        if im.height > 16000:  # WebP holds at most 16383 px a side: a very tall whole page is scaled down to fit
            im = im.resize((round(im.width * 16000 / im.height), 16000), Image.LANCZOS)
        im.save(dst, 'WEBP', quality=86, method=6)
    w, h = Image.open(dst).size
    pictures[name] = (os.path.realpath(src), w, h)
    return name, w, h


def fig(path, caption, name='', width=None):
    """width: optional, an int percent of the column the picture takes on a wide screen, centred (full under 900 px)."""
    assert width is None or (isinstance(width, int) and 20 <= width <= 100), 'picture width: a whole percent, 20 to 100'
    n, w, h = picture(path)
    alt = (name + ': ' if name else '') + caption
    who = '<span class="cual">%s</span>' % esc(name) if name else ''
    narrow = ' class="narrow" style="--w:%d%%%%"' % width if width else ''  # %% again: it joins the format string below
    return ('<figure data-name="%s"' + narrow + '><button type="button" class="pic" data-src="img/%s" aria-label="Zoom: %s">'
            '<img src="img/%s" width="%d" height="%d" alt="%s" loading="lazy" decoding="async"></button>'
            '<figcaption>%s<span class="ct">%s</span></figcaption></figure>') % (esc(name), n, esc(alt), n, w, h, esc(alt), who, rich(caption))


def marks(pid):
    return ('<span class="marks" role="group" aria-label="Your verdict">' + ''.join(
        '<button type="button" class="mark" data-prop="%s" data-val="%s" aria-pressed="false" disabled>%s</button>' % (pid, v, t)
        for v, t in (('yes', 'Yes'), ('no', 'No'), ('discuss', 'Discuss'))) + '</span>')


def props(items, title, hint):
    rows = ''.join('<li class="prop"><p>%s</p>%s</li>' % (rich(t), marks(uid('mark', pid))) for pid, t in items)
    return '<div class="props"><h3>%s</h3><p class="hint">%s</p><ol>%s</ol></div>' % (esc(title), esc(hint), rows)


def choice(pid, title, hint, options, rec):
    uid('mark', pid)
    # rec may be None, for a choice with no recommended option (the approval)
    assert rec is None or rec in [v for v, _ in options], 'choice %s: the recommended option is not among its letters' % pid
    rows = ''
    for val, text in options:
        tag = '<span class="rec">%s</span>' % esc(C.REC) if val == rec else ''
        rows += ('<button type="button" class="mark opt" data-prop="%s" data-val="%s" aria-pressed="false" disabled>'
                 '<span class="letra">%s</span><span class="otxt">%s</span>%s</button>') % (pid, val, val, rich(text), tag)
    return ('<div class="props"><h3>%s</h3><p class="hint">%s</p><div class="opts" role="group" aria-label="%s">%s</div></div>'
            % (esc(title), esc(hint), esc(title), rows))


def sheet(doc, title, questions, label, placeholder):
    qs = ''
    for i, q in enumerate(questions, 1):
        fid = 'q-%s-%d' % (doc, i)
        qs += ('<div class="q"><label class="pregunta" for="%s">%s</label>'
               '<textarea id="%s" data-q="q%d" rows="2" disabled></textarea></div>') % (fid, rich(q), fid, i)
    tid = 't-' + doc
    return ('<div class="sheet"><div class="sheet-in"><h3>%s</h3>%s'
            '<div class="q"><label for="%s">%s</label><textarea id="%s" data-campo="texto" rows="3" placeholder="%s" disabled></textarea></div>'
            '<div class="foot"><button type="button" class="btn guardar" disabled>Save</button>'
            '<button type="button" class="btn sec descartar" hidden>Discard draft</button><span class="st" role="status"></span></div>'
            '</div></div>') % (esc(title), qs, tid, esc(label), tid, esc(placeholder))


def block(doc, b):
    k = b[0]
    if k == 'lead':
        return '<p class="veredicto">%s</p>' % rich(b[1])
    if k == 'p':
        return '<p class="texto">%s</p>' % rich(b[1])
    if k == 'h':
        return '<h3 class="h-op">%s</h3>' % rich(b[1])
    if k == 'ul':
        return '<div class="blk puntos"><ul>%s</ul></div>' % ''.join('<li>%s</li>' % rich(x) for x in b[1])
    if k == 'ol':
        return '<ol class="tesis ancha">%s</ol>' % ''.join('<li>%s</li>' % rich(x) for x in b[1])
    if k == 'vision':
        return '<blockquote class="vision">%s</blockquote>' % rich(b[1])
    if k == 'contra':
        return '<div class="contra"><h3>%s</h3><ul>%s</ul></div>' % (esc(b[1]), ''.join('<li>%s</li>' % rich(x) for x in b[2]))
    if k == 'ruta':
        return '<p class="ruta">%s</p>' % esc(b[1])
    if k == 'note':
        return '<p class="nota">%s</p>' % rich(b[1])
    if k == 'marks':
        return props(b[3], b[1], b[2])
    if k == 'choice':
        return choice(b[1], b[2], b[3], b[4], b[5])
    if k == 'sheet':
        return sheet(doc, b[1], b[2], b[3], b[4])
    if k == 'fig':
        return '<div class="vis fig">%s</div>' % fig(b[1], b[2], width=b[3] if len(b) > 3 else None)
    if k == 'pair':
        assert len(b[2]) == 2, 'a pair has two pictures'
        cols = ''.join('<div><p class="col-name">%s</p>%s</div>' % (esc(lab), fig(p, c, lab)) for lab, p, c in b[2])
        return '<div class="vis pair"><h3 class="lbl">%s</h3><div class="cols2">%s</div></div>' % (esc(b[1]), cols)
    if k == 'compare':
        sid, opts = uid('compare', b[1]), b[3]
        assert len(opts) in (2, 3), 'compare %s: two or three pictures' % sid
        cols = ''.join('<div><p class="col-name">%s</p>%s</div>' % (esc(n), fig(p, c, n)) for n, p, c in opts)
        return ('<div class="vis compare" id="cmp-%s"><h3 class="lbl">%s</h3><div class="cols%d">%s</div></div>'
                % (sid, esc(b[2]), len(opts), cols))
    if k == 'switch':
        sid, q, where, opts, d = uid('switch', b[1]), b[2], b[3], b[4], b[5]
        assert 2 <= len(opts) <= 6 and 0 <= d < len(opts), 'switch %s: 2 to 6 options and a default among them' % sid
        segs = ''.join('<button type="button" class="seg" aria-pressed="%s" aria-controls="sw-%s-%d">%s</button>'
                       % ('true' if i == d else 'false', sid, i, esc(o[0])) for i, o in enumerate(opts))
        figs = ''.join(fig(o[1], o[2], o[0], o[3] if len(o) > 3 else None).replace(
                           '<figure ', '<figure id="sw-%s-%d"%s ' % (sid, i, '' if i == d else ' hidden'), 1)
                       for i, o in enumerate(opts))
        return ('<div class="vis switch" id="sw-%s"><div class="sw-head"><p class="sw-q" id="sw-%s-q">%s</p>'
                '<div class="segs" role="group" aria-labelledby="sw-%s-q">%s</div>%s</div>%s</div>'
                % (sid, sid, esc(q), sid, segs, '<span class="sw-where">%s</span>' % esc(where) if where else '', figs))
    if k == 'diffs':
        rows = ''.join('<dt>%s</dt><dd>%s</dd>' % (rich(a), rich(w)) for a, w in b[2])
        return '<div class="diffs"><h3 class="lbl">%s</h3><dl>%s</dl></div>' % (esc(b[1]), rows)
    raise ValueError('unknown block kind: %r' % (k,))


body, toc, docs, cuentan, asks = '', [], [], [], 0
for n, s in enumerate(C.SECS, 1):
    pid = uid('part', s['id'])
    assert pid not in RESERVED, 'part id %r is taken by the page' % pid
    kinds = [b[0] for b in s['blocks']]
    assert kinds.count('sheet') <= 1, '%s: at most one sheet per part (the script binds one sheet to its part)' % pid
    if 'marks' in kinds or 'choice' in kinds:
        assert 'sheet' in kinds, '%s: a part with marks or a choice needs its sheet, where the save status shows' % pid
        cuentan.append(pid)
    for b in s['blocks']:
        asks += len(b[3]) if b[0] == 'marks' else 1 if b[0] == 'choice' else 0
    body += '''
<section class="sec" id="%s" data-doc="%s">
  <div class="sec-head"><span class="sec-n">%02d</span><h2>%s</h2></div>
  %s
  %s
</section>''' % (pid, pid, n, esc(s['titulo']), '<p class="sec-sub">%s</p>' % esc(s['sub']) if s['sub'] else '',
                 '\n  '.join(block(pid, b) for b in s['blocks']))
    toc.append('<li><a href="#%s"><span class="n">%02d</span><span class="t">%s</span></a></li>' % (pid, n, esc(s['titulo'])))
    docs.append(pid)

three = ''.join('<div><h2>%s</h2>%s</div>' % (esc(t), ''.join('<p>%s</p>' % rich(p) for p in ps)) for t, ps in C.THREE)

PAGE = r'''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>@@TITLE@@</title>
<meta name="claude:search" content="@@SEARCH@@">
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>@@CSS@@</style>
</head>
<body>
<div class="wrap">
  <header class="top">
    <p class="eyebrow">@@EYEBROW@@</p>
    <h1>@@H1@@</h1>
    <p class="lead">@@LEAD@@</p>
    <div class="three">@@THREE@@</div>
    <input type="checkbox" id="yo-primero" hidden>
  </header>
  <div id="estado" class="banner" role="status" hidden></div>
  <nav class="toc" aria-label="Contents">
    <h2>Contents</h2>
    <ol>@@TOC@@</ol>
    <p class="cuenta">Reviewed <b class="n-hechos">0</b> of @@NCUENTAN@@ sections.</p>
  </nav>
  <main>
@@BODY@@
    <footer>@@FOOT@@</footer>
  </main>
</div>
<div class="luz" id="luz" role="dialog" aria-modal="true" aria-label="Enlarged figure" hidden>
  <button type="button" class="luz-x" id="luz-x">Close ✕</button>
  <span class="luz-n" id="luz-n"></span>
  <button type="button" class="luz-nav" id="luz-prev" aria-label="Previous" hidden>‹</button>
  <button type="button" class="luz-nav" id="luz-next" aria-label="Next" hidden>›</button>
  <div class="luz-in"><img id="luz-img" alt=""><p id="luz-cap"></p></div>
</div>
<script>@@JS@@</script>
<script>@@JS2@@</script>
</body>
</html>
'''

css = CSS.replace('@@LIGHT@@', tokens(LIGHT)).replace('@@DARK4@@', tokens(DARK, '    ')).replace('@@DARK@@', tokens(DARK))
js = (JS.replace('@@DRAFTS@@', json.dumps(C.DRAFTS))
        .replace('@@DOCS@@', json.dumps(docs)).replace('@@CUENTAN@@', json.dumps(cuentan)))
page = (PAGE.replace('@@CSS@@', css).replace('@@JS@@', js).replace('@@JS2@@', JS2).replace('@@TOC@@', ''.join(toc))
        .replace('@@NCUENTAN@@', str(len(cuentan))).replace('@@BODY@@', body).replace('@@THREE@@', three)
        .replace('@@TITLE@@', esc(C.TITLE)).replace('@@SEARCH@@', esc(C.SEARCH))
        .replace('@@EYEBROW@@', esc(C.EYEBROW)).replace('@@H1@@', esc(C.H1)).replace('@@LEAD@@', rich(C.LEAD))
        .replace('@@FOOT@@', esc(C.FOOT)))
assert '@@' not in page, 'a placeholder was left in the page'
assert not re.search(r'(src|href)="(https?:)?//', page), 'the page would load something from the network'
open(ROOT + 'index.html', 'w', encoding='utf-8').write(page)

# the list of files a publishing call needs: the page and exactly the pictures it names
files = [{'as': 'index.html', 'path': ROOT + 'index.html'}] + [{'as': 'img/' + p, 'path': IMG + p} for p in sorted(pictures)]
open(os.path.join(HERE, 'files.json'), 'w', encoding='utf-8').write(json.dumps(files, indent=1) + '\n')

# the page's words alone, for a reader that checks them cold
plain = [C.EYEBROW, C.H1, '', C.LEAD, '']
for t, ps in C.THREE:
    plain += ['[%s] %s' % (t, ' '.join(ps))]
for n, s in enumerate(C.SECS, 1):
    plain += ['', '## %d. %s' % (n, s['titulo']), s['sub']]
    for b in s['blocks']:
        k = b[0]
        if k in ('lead', 'p', 'vision', 'ruta', 'note'):
            plain.append(('> ' if k == 'vision' else '(note) ' if k == 'note' else '') + b[1])
        elif k == 'h':
            plain += ['', '### ' + b[1]]
        elif k in ('ul', 'ol'):
            plain += ['%s %s' % ('-' if k == 'ul' else '%d.' % i, x) for i, x in enumerate(b[1], 1)]
        elif k == 'contra':
            plain += ['[%s]' % b[1]] + ['- ' + x for x in b[2]]
        elif k == 'marks':
            plain += ['[%s · yes / no / discuss]' % b[1]] + ['- (%s) %s' % (i, t) for i, t in b[3]]
        elif k == 'choice':
            plain += ['[%s]' % b[2], '(subtitle note) ' + b[3]] + ['- (%s%s) %s' % (v, ', «%s»' % C.REC if v == b[5] else '', t) for v, t in b[4]]
        elif k == 'sheet':
            plain += ['[Sheet: %s]' % b[1]] + ['- question: ' + q for q in b[2]] + ['- free text: %s%s' % (b[3], (' (%s)' % b[4]) if b[4] else '')]
        elif k == 'fig':
            plain.append('[Figure %s] %s' % (os.path.basename(b[1]), b[2]))
        elif k == 'pair':
            plain += ['[Pair: %s]' % b[1]] + ['- %s (%s): %s' % (lab, os.path.basename(p), c) for lab, p, c in b[2]]
        elif k == 'compare':
            plain += ['[Compare: %s]' % b[2]] + ['- %s (%s): %s' % (nm, os.path.basename(p), c) for nm, p, c in b[3]]
        elif k == 'switch':
            plain += ['[Switch: %s · %s]' % (b[2], b[3])] + ['- %s%s (%s): %s' % (o[0], ' (default)' if i == b[5] else '', os.path.basename(o[1]), o[2])
                                                         for i, o in enumerate(b[4])]
        elif k == 'diffs':
            plain += ['[%s]' % b[1]] + ['- %s: %s' % (a, w) for a, w in b[2]]
plain += ['', '[Footer] ' + C.FOOT]
open(os.path.join(HERE, 'page.txt'), 'w', encoding='utf-8').write('\n'.join(plain) + '\n')

have = set(x for x in os.listdir(IMG) if x.endswith('.webp'))
print('index.html', len(page.encode()) // 1024, 'KB ·', len(docs), 'documents ·', len(cuentan), 'parts with a decision ·',
      asks, 'marks asked of him ·', len(pictures), 'pictures,', sum(os.path.getsize(IMG + p) for p in pictures) // 1024, 'KB')
print('documents:', ' '.join(docs), '· words:', sum(len(x.split()) for x in plain))
print('in img/ and not named by the page:', sorted(have - set(pictures)) or 'none')
