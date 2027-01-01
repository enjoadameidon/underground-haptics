"""Minimal read-only PINE client for PCSX2.
This Source Code Form is subject to the terms of the Mozilla Public License, v. 2.0. https://mozilla.org/MPL/2.0/"""
import socket,struct,os
class Pine:
    def __init__(s):
        s.s=socket.socket(socket.AF_UNIX); s.s.settimeout(5); s.s.connect(os.path.join(os.environ.get('XDG_RUNTIME_DIR','/run/user/1000'),'pcsx2.sock'))
    def roh(s,b):
        s.s.sendall(struct.pack('<I',len(b)+4)+b); k=s._n(4); n=struct.unpack('<I',k)[0]; r=s._n(n-4)
        if r[0]: raise IOError('PINE-Fehler')
        return r[1:]
    def _n(s,n):
        b=bytearray()
        while len(b)<n:
            t=s.s.recv(min(1<<20,n-len(b)))
            if not t: raise EOFError
            b+=t
        return bytes(b)
    def anfrage(s,adr): return b''.join(struct.pack('<BI',2,a) for a in adr)
    def block(s,a,n):
        aus=[]
        for o in range(a,a+n,400000):
            m=min(400000,a+n-o); aus.append(s.roh(b''.join(struct.pack('<BI',3,x) for x in range(o,o+m,8))))
        return b''.join(aus)
    def kennung(s):
        """Serial of the running game, e.g. SLES-51967 (empty if none)."""
        try: return s.roh(b'\x0c')[4:].split(b'\0')[0].decode('latin1')
        except IOError: return ''
