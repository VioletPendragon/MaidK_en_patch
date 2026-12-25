"""Check translations in text/*.json files.
  python tools/tl_check.py text/xxx.json [more files...]
Reports: untranslated ids, Japanese left in 'en', lines that overflow the 3-line message box
(after auto word-wrap), and leftover markup (ruby [..], %codes, full-width quotes)."""
import sys, os, json, re
sys.stdout.reconfigure(encoding='utf-8')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tl
MAXL = tl.CFG.get('max_lines', 3)
JP = re.compile(r'[\u3040-\u30ff\u4e00-\u9fff\uff01-\uff5e「」『』]')
ok = True
for tf in sys.argv[1:]:
    es = json.load(open(tf, encoding='utf-8'))
    miss = [e['id'] for e in es if not e.get('en')]
    probs = []
    for e in es:
        en = e.get('en') or ''
        if not en: continue
        if JP.search(re.sub(r'%[^;]*;', '', en)): probs.append((e['id'], 'japanese/full-width chars left'))
        if re.search(r'\[[^\]]*\]', en): probs.append((e['id'], 'ruby brackets left'))
        body = re.sub(r'^(%d;)+', '', en).replace('\\n', '')
        if re.search(r'[&#$\\%\[\]]', body): probs.append((e['id'], 'engine special char (& # $ \\ % [ ]) - crashes/garbles the text renderer; rephrase (e.g. & -> and)'))
        _, nl = tl.wrap(en)
        if nl > MAXL: probs.append((e['id'], f'OVERFLOW {nl} lines > {MAXL} - shorten'))
    print(f'{tf}: {len(es)-len(miss)}/{len(es)} translated, {len(probs)} problems')
    if miss: print('  untranslated:', ' '.join(miss[:60]) + (' ...' if len(miss) > 60 else ''))
    for i, p in probs: print(f'  {i}: {p}')
    ok = ok and not miss and not probs
print('ALL OK' if ok else 'ISSUES FOUND')
