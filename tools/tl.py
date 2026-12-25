"""Translation tool for Maid Kyouiku (KiriKiri Z / KAGEX .scn scenarios)

  python tl.py extract   -> reads dump/*.txt.scn, writes text/<scenario>.json + names.json
                            (existing translations in those files are kept)
  python tl.py build     -> writes translated .scn files into <game>/tl_patch/
  python tl.py stats     -> progress report
  python tl.py export    -> text/*.json -> en/*.json  (English + ids + jp fingerprint only; this is what git tracks)
  python tl.py import    -> en/*.json -> text/*.json  (after extract; fills 'en' where the jp fingerprint matches)

Translation files (text/*.json): list of entries
  {"id": "scene:index", "name": "<speaker jp>", "jp": "<original>", "en": "<your translation>"}
  - leave "en" empty to keep the Japanese line
  - "\\n" in en = forced line break;  [reading]base = ruby;  %...; codes are engine font/size codes
names.json: {"<jp name>": "<en name>"}  - speaker names + chapter titles
"""
import sys, os, json, re, glob
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from psb import PSB

ROOT = os.path.dirname(HERE)
CFG = json.load(open(os.path.join(ROOT, 'config.json'), encoding='utf-8'))
GAME = CFG['game_dir']
DUMP = os.path.join(ROOT, 'dump'); PATCH = os.path.join(GAME, 'tl_patch')
TEXT = os.path.join(ROOT, 'text'); EN = os.path.join(ROOT, 'en'); NAMES = os.path.join(ROOT, 'names.json')

def scn_files(): return sorted(glob.glob(os.path.join(DUMP, '*.txt.scn')))
def tl_path(scn): return os.path.join(TEXT, os.path.basename(scn)[:-len('.txt.scn')] + '.json')
def load_json(p, default):
    return json.load(open(p, encoding='utf-8')) if os.path.exists(p) else default
def save_json(p, obj):
    with open(p, 'w', encoding='utf-8', newline='\n') as f: json.dump(obj, f, ensure_ascii=False, indent=1); f.write('\n')

def plain(s):
    """strip markup -> (reading-version, base-version) as the engine stores them"""
    s = s.replace('\\n', '')
    s = re.sub(r'%[^;]*;', '', s)
    reading = re.sub(r'\[([^\],]*)(?:,\d+)?\]([^\[]?)', lambda m: m.group(1), s)  # approx
    base = re.sub(r'\[[^\]]*\]', '', s)
    return reading, base

_font = None
def measure(s):
    global _font
    if _font is None:
        from fontmetrics import Font
        _font = Font(os.path.join(ROOT, CFG.get('font', 'fonts/sourcehansansjp-bold.otf')))
    s = re.sub(r'%[^;]*;', '', s); s = re.sub(r'\[[^\]]*\]', '', s)
    return _font.width(s, CFG.get('font_size', 36))

def wrap(txt):
    """word-wrap English text for the message window; explicit \\n kept. returns (text, line_count)"""
    W = CFG.get('wrap_width', 1200)
    out = []
    for para in txt.split('\\n'):
        line = ''
        for word in para.split(' '):
            cand = word if not line else line + ' ' + word
            if measure(cand) <= W or not line: line = cand
            else: out.append(line); line = word
            while measure(line) > W:          # single overlong word: hard split
                k = len(line)
                while k > 1 and measure(line[:k]) > W: k -= 1
                out.append(line[:k]); line = line[k:]
        out.append(line)
    return '\\n'.join(out), len(out)

def extract():
    os.makedirs(TEXT, exist_ok=True)
    names = load_json(NAMES, {})
    n_lines = 0
    for f in scn_files():
        root = PSB(open(f, 'rb').read()).root
        old = {e['id']: e for e in load_json(tl_path(f), [])}
        out = []
        for si, sc in enumerate(root['scenes']):
            if sc.get('title'): names.setdefault(sc['title'], '')
            for ti, t in enumerate(sc.get('texts') or []):
                spk = t[0]; v = t[1][0]; disp = v[0]
                for n in (spk, disp):
                    if n: names.setdefault(n, '')
                e = {'id': f'{si}:{ti}', 'name': disp or spk, 'jp': v[1], 'en': ''}
                o = old.get(e['id'])
                if o and o.get('jp') == e['jp']: e['en'] = o.get('en', '')
                out.append(e); n_lines += 1
        save_json(tl_path(f), out)
    save_json(NAMES, names)
    print(f'extracted {n_lines} lines from {len(scn_files())} scenarios -> {TEXT}')

def build():
    os.makedirs(PATCH, exist_ok=True)
    names = {k: v for k, v in load_json(NAMES, {}).items() if v}
    built = 0; overflow = []
    for f in scn_files():
        tl = {e['id']: e for e in load_json(tl_path(f), [])}
        p = PSB(open(f, 'rb').read())
        changed = False
        for si, sc in enumerate(p.root['scenes']):
            if sc.get('title') in names: sc['title'] = names[sc['title']]; changed = True
            for ti, t in enumerate(sc.get('texts') or []):
                v = t[1][0]
                # speaker display name: field [0] overrides the name box
                shown = v[0] or t[0]
                if shown and shown in names: v[0] = names[shown]; changed = True
                e = tl.get(f'{si}:{ti}')
                if not e or not e.get('en') or e['jp'] != v[1]: continue
                txt, nl = wrap(e['en']) if CFG.get('auto_wrap', True) else (e['en'], 0)
                if nl > CFG.get('max_lines', 3): overflow.append(f"{os.path.basename(tl_path(f))} {e['id']} ({nl} lines)")
                v[1] = txt
                r, b = plain(txt)
                v[2] = len(b)
                if len(v) >= 5 or txt != b:
                    del v[3:]; v += [r, b]
                changed = True
        out = os.path.join(PATCH, os.path.basename(f))
        if changed:
            open(out, 'wb').write(p.build()); built += 1
        elif os.path.exists(out): os.remove(out)
    print(f'built {built} patched scenarios -> {PATCH}')
    if overflow:
        print(f'WARNING: {len(overflow)} lines are longer than the message window ({CFG.get("max_lines",3)} lines) - shorten or split them:')
        for o in overflow: print('  ', o)

def stats():
    tot = done = 0
    for f in scn_files():
        es = load_json(tl_path(f), []); d = sum(1 for e in es if e.get('en'))
        tot += len(es); done += d
        print(f'{os.path.basename(tl_path(f)):40s} {d:5d}/{len(es):5d}')
    print(f'TOTAL {done}/{tot} ({100*done/max(tot,1):.1f}%)')

def fp(jp):
    import zlib
    return format(zlib.crc32(jp.encode('utf-8')), '08x')

def export():
    os.makedirs(EN, exist_ok=True)
    n = 0
    for tf in sorted(glob.glob(os.path.join(TEXT, '*.json'))):
        es = load_json(tf, [])
        out = [{'id': e['id'], 'fp': fp(e['jp']), 'en': e.get('en', '')} for e in es]
        save_json(os.path.join(EN, os.path.basename(tf)), out); n += 1
    print(f'exported {n} files -> {EN}')

def import_():
    done = miss = stale = 0
    for ef in sorted(glob.glob(os.path.join(EN, '*.json'))):
        tf = os.path.join(TEXT, os.path.basename(ef))
        if not os.path.exists(tf): print('no text file (run extract first):', os.path.basename(tf)); miss += 1; continue
        en = {e['id']: e for e in load_json(ef, [])}
        es = load_json(tf, [])
        for e in es:
            x = en.get(e['id'])
            if not x or not x.get('en'): continue
            if x['fp'] != fp(e['jp']): stale += 1; continue
            e['en'] = x['en']; done += 1
        save_json(tf, es)
    print(f'imported {done} lines' + (f', {stale} skipped (Japanese changed)' if stale else '') + (f', {miss} files missing' if miss else ''))

if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    {'extract': extract, 'build': build, 'stats': stats, 'export': export, 'import': import_}[sys.argv[1] if len(sys.argv) > 1 else 'stats']()
