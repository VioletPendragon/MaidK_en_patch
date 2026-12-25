"""Tiny OpenType advance-width reader (cmap 4/12 + hmtx) for measuring text."""
import struct
class Font:
    def __init__(self, path):
        b = self.b = open(path, 'rb').read()
        n = struct.unpack('>H', b[4:6])[0]; t = {}
        for i in range(n):
            tag, _, off, ln = struct.unpack('>4sIII', b[12+16*i:28+16*i]); t[tag.decode()] = off
        self.upem = struct.unpack('>H', b[t['head']+18:t['head']+20])[0]
        nh = struct.unpack('>H', b[t['hhea']+34:t['hhea']+36])[0]
        hm = t['hmtx']; self.adv = [struct.unpack('>H', b[hm+4*i:hm+4*i+2])[0] for i in range(nh)]
        self.cmap = {}; c = t['cmap']; nt = struct.unpack('>H', b[c+2:c+4])[0]; best = None
        for i in range(nt):
            pid, eid, off = struct.unpack('>HHI', b[c+4+8*i:c+12+8*i]); fmt = struct.unpack('>H', b[c+off:c+off+2])[0]
            if pid in (0, 3) and fmt in (4, 12) and (best is None or fmt > best[0]): best = (fmt, c+off)
        fmt, o = best
        if fmt == 12:
            ng = struct.unpack('>I', b[o+12:o+16])[0]
            for i in range(ng):
                s, e, g = struct.unpack('>III', b[o+16+12*i:o+28+12*i])
                for k in range(e-s+1): self.cmap[s+k] = g+k
        else:
            sc = struct.unpack('>H', b[o+6:o+8])[0]//2; ends = o+14; starts = ends+2*sc+2; deltas = starts+2*sc; ros = deltas+2*sc
            for i in range(sc):
                e, s = struct.unpack('>H', b[ends+2*i:ends+2*i+2])[0], struct.unpack('>H', b[starts+2*i:starts+2*i+2])[0]
                d, ro = struct.unpack('>h', b[deltas+2*i:deltas+2*i+2])[0], struct.unpack('>H', b[ros+2*i:ros+2*i+2])[0]
                for ch in range(s, e+1):
                    if ch == 0xFFFF: continue
                    if ro == 0: g = (ch+d) & 0xFFFF
                    else:
                        g = struct.unpack('>H', b[ros+2*i+ro+2*(ch-s):ros+2*i+ro+2*(ch-s)+2])[0]
                        if g: g = (g+d) & 0xFFFF
                    self.cmap[ch] = g
    def width(self, s, size):
        tot = 0
        for ch in s:
            g = self.cmap.get(ord(ch), 0); tot += self.adv[min(g, len(self.adv)-1)]
        return tot * size / self.upem
