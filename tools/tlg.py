"""TLG5 decode/encode (KiriKiri image format). Encoder writes uncompressed (raw) blocks."""
import struct
from PIL import Image

def decode(data):
    assert data[:11] == b'TLG5.0\x00raw\x1a', 'not TLG5'
    colors = data[11]; w, h, bh = struct.unpack('<III', data[12:24])
    nblk = (h + bh - 1) // bh; o = 24 + 4 * nblk
    text = bytearray(4096); r = 0
    out = bytearray(w * h * 4); upper = bytearray(w * 4)
    for by in range(0, h, bh):
        rows = min(bh, h - by); chans = []
        for c in range(colors):
            mark = data[o]; size = struct.unpack('<I', data[o+1:o+5])[0]; o += 5
            src = data[o:o+size]; o += size
            if mark:
                chans.append(bytes(src))
            else:
                buf = bytearray(); i = 0; flags = 0; fl = 0
                n = w * rows
                while len(buf) < n and i < len(src):
                    if fl == 0: flags = src[i]; i += 1; fl = 8
                    if flags & 1:
                        b0, b1 = src[i], src[i+1]; i += 2
                        pos = b0 | ((b1 & 0x0f) << 8); ln = (b1 >> 4) + 3
                        if ln == 18: ln += src[i]; i += 1
                        for _ in range(ln):
                            ch = text[pos]; buf.append(ch); text[r] = ch; r = (r + 1) & 0xfff; pos = (pos + 1) & 0xfff
                    else:
                        ch = src[i]; i += 1; buf.append(ch); text[r] = ch; r = (r + 1) & 0xfff
                    flags >>= 1; fl -= 1
                chans.append(bytes(buf))
        for y in range(rows):
            pb = pg = pr = pa = 0; base = y * w; row = bytearray(w * 4)
            for x in range(w):
                g = chans[1][base+x]; b = (chans[0][base+x] + g) & 255; rr = (chans[2][base+x] + g) & 255
                a = chans[3][base+x] if colors == 4 else 255
                pb = (pb + b) & 255; pg = (pg + g) & 255; pr = (pr + rr) & 255; pa = (pa + a) & 255
                k = x * 4
                row[k] = (upper[k] + pb) & 255; row[k+1] = (upper[k+1] + pg) & 255
                row[k+2] = (upper[k+2] + pr) & 255; row[k+3] = (upper[k+3] + pa) & 255 if colors == 4 else 255
            upper = row; out[(by+y)*w*4:(by+y+1)*w*4] = row
    img = Image.frombytes('RGBA', (w, h), bytes(out), 'raw', 'BGRA')
    return img

def encode(img, bh=4):
    img = img.convert('RGBA'); w, h = img.size
    px = img.tobytes('raw', 'BGRA')
    nblk = (h + bh - 1) // bh
    blocks = []; upper = bytes(w * 4)
    for by in range(0, h, bh):
        rows = min(bh, h - by); ch = [bytearray() for _ in range(4)]
        for y in range(rows):
            row = px[(by+y)*w*4:(by+y+1)*w*4]
            pb = pg = pr = pa = 0
            for x in range(w):
                k = x * 4
                db = (row[k] - upper[k]) & 255; dg = (row[k+1] - upper[k+1]) & 255
                dr = (row[k+2] - upper[k+2]) & 255; da = (row[k+3] - upper[k+3]) & 255
                b = (db - pb) & 255; g = (dg - pg) & 255; r = (dr - pr) & 255; a = (da - pa) & 255
                pb, pg, pr, pa = db, dg, dr, da
                ch[0].append((b - g) & 255); ch[1].append(g); ch[2].append((r - g) & 255); ch[3].append(a)
            upper = row
        blk = b''.join(b'\x01' + struct.pack('<I', len(c)) + bytes(c) for c in ch)
        blocks.append(blk)
    return (b'TLG5.0\x00raw\x1a' + bytes([4]) + struct.pack('<III', w, h, bh)
            + b''.join(struct.pack('<I', len(b)) for b in blocks) + b''.join(blocks))
