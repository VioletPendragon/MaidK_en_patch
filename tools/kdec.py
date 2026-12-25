import zlib,sys
def dec(b):
    if b[:2]==b'\xfe\xfe':
        mode=b[2]
        if mode==2: return zlib.decompress(b[0x15:]).decode('utf-16le')
        d=bytearray(b[5:])
        for i in range(0,len(d)-1,2):
            c=d[i]|d[i+1]<<8
            if mode==1: c=((c&0xaaaa)>>1)|((c&0x5555)<<1)
            elif c>=0x20: c^=(((c&0xfe)<<8)^1)
            d[i]=c&255; d[i+1]=c>>8
        return bytes(d).decode('utf-16le','replace')
    if b[:2]==b'\xff\xfe': return b[2:].decode('utf-16le')
    if b[:3]==b'\xef\xbb\xbf': return b[3:].decode()
    try: return b.decode('utf-8')
    except: return b.decode('cp932','replace')
if __name__=='__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    print(dec(open(sys.argv[1],'rb').read()))
