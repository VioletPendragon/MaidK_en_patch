"""Read/replace the string constant table of compiled TJS2 bytecode (TJS2100)."""
import struct
def _pad(n): return (n + 3) & ~3
class TJS2:
    def __init__(self, b):
        assert b[:8] == b'TJS2100\0', 'not TJS2 bytecode'
        assert b[12:16] == b'DATA'
        self.b = b; dsize = struct.unpack('<I', b[16:20])[0]
        self.data_end = 12 + dsize
        o = 20
        n = struct.unpack('<I', b[o:o+4])[0]; o += 4 + _pad(n)           # bytes
        n = struct.unpack('<I', b[o:o+4])[0]; o += 4 + _pad(n * 2)       # shorts
        n = struct.unpack('<I', b[o:o+4])[0]; o += 4 + n * 4             # ints
        n = struct.unpack('<I', b[o:o+4])[0]; o += 4 + n * 8             # longs
        n = struct.unpack('<I', b[o:o+4])[0]; o += 4 + n * 8             # doubles
        self.str_start = o
        n = struct.unpack('<I', b[o:o+4])[0]; o += 4; self.strings = []
        for _ in range(n):
            ln = struct.unpack('<I', b[o:o+4])[0]; o += 4
            self.strings.append(b[o:o+ln*2].decode('utf-16le', 'surrogatepass')); o += _pad(ln * 2)
        self.str_end = o
    def build(self):
        out = bytearray(struct.pack('<I', len(self.strings)))
        for s in self.strings:
            e = s.encode('utf-16le', 'surrogatepass'); out += struct.pack('<I', len(e)//2) + e + b'\0' * (_pad(len(e)) - len(e))
        b = self.b
        data = b[20:self.str_start] + bytes(out) + b[self.str_end:self.data_end]
        rest = b[self.data_end:]
        res = b'TJS2100\0' + struct.pack('<I', 0) + b'DATA' + struct.pack('<I', 8 + len(data)) + data + rest
        return res[:8] + struct.pack('<I', len(res)) + res[12:]
