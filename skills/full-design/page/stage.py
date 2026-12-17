#!/usr/bin/env python3
"""stage.py: copies a built page, artifact/index.html and exactly the pictures files.json names, to the folder it is
published from, and writes publish.json there: [{"as": ..., "path": <the copy>}, ...], what publish_files takes. It
publishes nothing. It refuses while a placeholder is left, and a destination that holds another page's files.

    python3 stage.py <the piece's page folder> <destination>"""
import json, os, shutil, sys
if len(sys.argv) != 3:
    sys.exit('usage: python3 stage.py <page folder> <destination>')
HERE, DST = os.path.abspath(sys.argv[1]), os.path.join(os.path.abspath(sys.argv[2]), '')
files = json.load(open(os.path.join(HERE, 'files.json'), encoding='utf-8'))
html = open(os.path.join(HERE, 'artifact', 'index.html'), encoding='utf-8').read()
if 'img/pendiente--' in html or '(pendiente: se mide en el dibujo final)' in html:
    sys.exit('stage.py: the page still holds a placeholder or a pending measure; nothing staged')
mark = DST + '.page-of'
if os.path.isdir(DST) and os.listdir(DST) and not (os.path.isfile(mark) and open(mark).read() == HERE):
    sys.exit('stage.py: %s holds files of another page; nothing staged' % DST)
os.makedirs(DST + 'img', exist_ok=True)
open(mark, 'w').write(HERE)
out = []
for f in files:
    shutil.copy2(f['path'], DST + f['as'])
    out.append({'as': f['as'], 'path': DST + f['as']})
open(DST + 'publish.json', 'w', encoding='utf-8').write(json.dumps(out))
print('staged', len(out), 'files in', DST)
