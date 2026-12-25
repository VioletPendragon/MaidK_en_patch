"""Build translated UI text files from ui_text.json into <game>/tl_patch.
  text_files: help/tips .txt files - each tab-separated message segment is looked up and replaced
  bytecode:   compiled .tjs files - string constants that exactly match a key are replaced
"""
import sys, os, json
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from kdec import dec
from tjs2 import TJS2
ROOT = os.path.dirname(HERE)

def main():
    sys.stdout.reconfigure(encoding='utf-8')
    cfg = json.load(open(os.path.join(ROOT, 'config.json'), encoding='utf-8'))
    patch = os.path.join(cfg['game_dir'], 'tl_patch'); os.makedirs(patch, exist_ok=True)
    ui = json.load(open(os.path.join(ROOT, 'ui_text.json'), encoding='utf-8'))
    for name, tr in ui.get('text_files', {}).items():
        src = dec(open(os.path.join(ROOT, 'dump', name), 'rb').read())
        out = []; hit = set()
        for line in src.splitlines():
            if line.startswith('\t'):
                segs = line[1:].split('\t')
                for i, sg in enumerate(segs):
                    if tr.get(sg): segs[i] = tr[sg]; hit.add(sg)
                line = '\t' + '\t'.join(segs)
            out.append(line)
        open(os.path.join(patch, name), 'wb').write(b'\xff\xfe' + '\r\n'.join(out).encode('utf-16le') + '\r\n'.encode('utf-16le'))
        miss = [k for k in tr if k not in hit]
        print(f'{name}: {len(hit)} strings' + (f'  (unused: {miss})' if miss else ''))
    for name, tr in ui.get('bytecode', {}).items():
        t = TJS2(open(os.path.join(ROOT, 'dump', name), 'rb').read()); n = 0
        for i, s in enumerate(t.strings):
            if tr.get(s): t.strings[i] = tr[s]; n += 1
        open(os.path.join(patch, name), 'wb').write(t.build())
        print(f'{name}: {n} strings')

if __name__ == '__main__': main()
