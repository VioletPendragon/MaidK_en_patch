"""Merge translations into a text/*.json file.
  python tools/tl_apply.py <text/xxx.json> <patch.json>
patch.json: {"<id>": "<english>", ...}  (ids like "0:12"; only listed ids are changed)"""
import sys, json
sys.stdout.reconfigure(encoding='utf-8')
tf, pf = sys.argv[1], sys.argv[2]
es = json.load(open(tf, encoding='utf-8')); patch = json.load(open(pf, encoding='utf-8'))
ids = {e['id'] for e in es}
bad = [k for k in patch if k not in ids]
if bad: print('UNKNOWN ids (ignored):', bad)
n = 0
for e in es:
    if e['id'] in patch: e['en'] = patch[e['id']]; n += 1
with open(tf, 'w', encoding='utf-8', newline='\n') as f: json.dump(es, f, ensure_ascii=False, indent=1); f.write('\n')
print(f'applied {n} lines to {tf}')
