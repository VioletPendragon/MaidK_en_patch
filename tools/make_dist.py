"""Build the single-exe player installer:  python tools/make_dist.py
Packs <game>/version.dll + <game>/tl_patch/* into a raw-deflate payload, embeds it in installer/Installer.cs
compiled with the .NET Framework csc (ships with Windows), -> dist/MaidKyouiku_EN_Patch.exe
Re-run after every tl.py build / ui_*.py build."""
import os, sys, json, struct, zlib, hashlib, subprocess, datetime, tempfile, shutil
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
GAME = json.load(open(os.path.join(ROOT, 'config.json'), encoding='utf-8'))['game_dir']
SRC = os.path.join(ROOT, 'installer'); DIST = os.path.join(ROOT, 'dist')
OUT = os.path.join(DIST, 'MaidKyouiku_EN_Patch.exe')
CSC = os.path.join(os.environ.get('WINDIR', r'C:\Windows'), r'Microsoft.NET\Framework\v4.0.30319\csc.exe')

files = [('version.dll', os.path.join(GAME, 'version.dll'))]
pdir = os.path.join(GAME, 'tl_patch')
files += [(fn, os.path.join(pdir, fn)) for fn in sorted(os.listdir(pdir)) if os.path.isfile(os.path.join(pdir, fn))]
raw = bytearray(struct.pack('<i', len(files)))
for name, path in files:
    n = name.encode('utf-8'); d = open(path, 'rb').read()
    raw += struct.pack('<i', len(n)) + n + struct.pack('<i', len(d)) + d
co = zlib.compressobj(9, zlib.DEFLATED, -15)          # raw deflate = System.IO.Compression.DeflateStream
payload = co.compress(bytes(raw)) + co.flush()

exe_hash = hashlib.sha256(open(os.path.join(GAME, 'maid01.exe'), 'rb').read()).hexdigest().upper()
cs = open(os.path.join(SRC, 'Installer.cs'), encoding='utf-8').read()
cs = cs.replace('__EXE_SHA256__', exe_hash).replace('__BUILD__', datetime.date.today().isoformat())

tmp = tempfile.mkdtemp()
try:
    open(os.path.join(tmp, 'Installer.cs'), 'w', encoding='utf-8-sig').write(cs)
    open(os.path.join(tmp, 'payload'), 'wb').write(payload)
    os.makedirs(DIST, exist_ok=True)
    cmd = [CSC, '/nologo', '/target:winexe', '/optimize+', '/platform:anycpu', '/codepage:65001',
           '/win32manifest:' + os.path.join(SRC, 'app.manifest'),
           '/resource:' + os.path.join(tmp, 'payload') + ',payload',
           '/r:System.dll', '/r:System.Drawing.dll', '/r:System.Windows.Forms.dll',
           '/out:' + OUT, os.path.join(tmp, 'Installer.cs')]
    ico = os.path.join(SRC, 'icon.ico')
    if os.path.exists(ico): cmd.insert(-1, '/win32icon:' + ico)
    r = subprocess.run(cmd, capture_output=True, text=True, encoding='oem', errors='replace')
    if r.returncode: print(r.stdout, r.stderr); sys.exit('csc failed')
finally:
    shutil.rmtree(tmp, ignore_errors=True)
print(f'{len(files)-1} patch files + version.dll, exe sha256 {exe_hash[:12]}...  ->  {OUT} ({os.path.getsize(OUT)/1e6:.1f} MB)')
