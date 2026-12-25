"""Minimal PSB (v2/v3, unencrypted) reader/writer for KAGEX .scn scenario files."""
import struct

class Res:  # resource chunk reference
    __slots__=('idx',)
    def __init__(s,i): s.idx=i
    def __repr__(s): return f'Res({s.idx})'

def _uint(b,o,n): return int.from_bytes(b[o:o+n],'little'), o+n
def _parr(b,o):
    t=b[o]; o+=1
    cnt,o=_uint(b,o,t-0xC)
    e=b[o]-0xC; o+=1
    return [int.from_bytes(b[o+i*e:o+i*e+e],'little') for i in range(cnt)], o+cnt*e

class PSB:
    def __init__(self,data):
        b=self.b=data
        assert b[:4]==b'PSB\0', 'not PSB'
        self.version,self.encrypt=struct.unpack('<HH',b[4:8])
        assert self.encrypt==0, 'encrypted PSB not supported'
        h=struct.unpack('<9I',b[8:44]); self.hdr=h
        (_,o_names,o_stro,o_strd,o_cho,o_chl,o_chd,o_root)=h[:8]
        charset,o=_parr(b,o_names); tree,o=_parr(b,o); nidx,o=_parr(b,o)
        self.names_raw=b[o_names:o]
        self.names=[]
        for i in nidx:
            out=[]; ch=tree[i]
            while ch!=0:
                code=tree[ch]; out.append(ch-charset[code]); ch=code
            self.names.append(bytes(reversed(out)).decode('utf-8'))
        so,_=_parr(b,o_stro)
        self.strings=[b[o_strd+x:b.index(b'\0',o_strd+x)].decode('utf-8') for x in so]
        co,_=_parr(b,o_cho); cl,_=_parr(b,o_chl)
        self.chunks=[b[o_chd+x:o_chd+x+l] for x,l in zip(co,cl)]
        self.root=self._val(o_root)

    def _val(self,o):
        b=self.b; t=b[o]; o+=1
        if t==1: return None
        if t==2: return False
        if t==3: return True
        if 4<=t<=0xC: return int.from_bytes(b[o:o+t-4],'little',signed=True) if t>4 else 0
        if 0xD<=t<=0x14: return _parr(b,o-1)[0]
        if 0x15<=t<=0x18: return self.strings[_uint(b,o,t-0x14)[0]]
        if 0x19<=t<=0x1C: return Res(_uint(b,o,t-0x18)[0])
        if t==0x1D: return 0.0
        if t==0x1E: return struct.unpack('<f',b[o:o+4])[0]
        if t==0x1F: return struct.unpack('<d',b[o:o+8])[0]
        if t==0x20:
            offs,o=_parr(b,o); return [self._val(o+x) for x in offs]
        if t==0x21:
            keys,o=_parr(b,o); offs,o=_parr(b,o)
            return {self.names[k]:self._val(o+x) for k,x in zip(keys,offs)}
        raise ValueError(f'unknown PSB type {t:#x} at {o-1:#x}')

    # ---------------- writer ----------------
    def build(self):
        name_index={n:i for i,n in enumerate(self.names)}
        strings=[]; sidx={}
        def S(s):
            if s not in sidx: sidx[s]=len(strings); strings.append(s)
            return sidx[s]
        def nbytes(v):
            n=1
            while v>=1<<(8*n): n+=1
            return n
        def packarr(vals):
            cnt=len(vals); cn=nbytes(cnt) if cnt else 1
            en=max([nbytes(v) for v in vals],default=1)
            return bytes([0xC+cn])+cnt.to_bytes(cn,'little')+bytes([0xC+en])+b''.join(v.to_bytes(en,'little') for v in vals)
        def enc(v):
            if v is None: return b'\x01'
            if v is False: return b'\x02'
            if v is True: return b'\x03'
            if isinstance(v,int):
                if v==0: return b'\x04'
                n=1
                while not (-(1<<(8*n-1))<=v<(1<<(8*n-1))): n+=1
                return bytes([4+n])+v.to_bytes(n,'little',signed=True)
            if isinstance(v,float):
                if v==0.0: return b'\x1d'
                f=struct.pack('<f',v)
                if struct.unpack('<f',f)[0]==v: return b'\x1e'+f
                return b'\x1f'+struct.pack('<d',v)
            if isinstance(v,str):
                i=S(v); n=nbytes(i); return bytes([0x14+n])+i.to_bytes(n,'little')
            if isinstance(v,Res):
                n=nbytes(v.idx); return bytes([0x18+n])+v.idx.to_bytes(n,'little')
            if isinstance(v,list):
                if v and all(type(x) is int and x>=0 for x in v) and False: pass
                parts=[enc(x) for x in v]
                return b'\x20'+_layout(parts)
            if isinstance(v,dict):
                items=sorted(v.items(),key=lambda kv:name_index[kv[0]])
                parts=[enc(x) for _,x in items]
                return b'\x21'+packarr([name_index[k] for k,_ in items])+_layout(parts)
            raise TypeError(type(v))
        def _layout(parts):
            offs=[]; data=bytearray(); seen={}
            for p in parts:
                if p in seen: offs.append(seen[p]); continue
                seen[p]=len(data); offs.append(len(data)); data+=p
            return packarr(offs)+bytes(data)
        self._intarr_types=None
        root=enc(self.root)
        sdata=bytearray(); soffs=[]
        for s in strings: soffs.append(len(sdata)); sdata+=s.encode('utf-8')+b'\0'
        coffs=[]; cdata=bytearray()
        for c in self.chunks: coffs.append(len(cdata)); cdata+=c
        hdrlen=44 if self.version>=3 else 40
        out=bytearray(hdrlen)
        o_names=len(out); out+=self.names_raw
        o_stro=len(out); out+=packarr(soffs)
        o_strd=len(out); out+=sdata
        o_cho=len(out); out+=packarr(coffs)
        o_chl=len(out); out+=packarr([len(c) for c in self.chunks])
        o_root=len(out); out+=root
        o_chd=len(out); out+=cdata
        struct.pack_into('<4sHHI',out,0,b'PSB\0',self.version,0,hdrlen)
        struct.pack_into('<7I',out,12,o_names,o_stro,o_strd,o_cho,o_chl,o_chd,o_root)
        if self.version>=3:
            import zlib
            struct.pack_into('<I',out,40,zlib.adler32(bytes(out[8:40])))
        return bytes(out)
