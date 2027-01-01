"""Finds the player's car in the memory of the game.
This Source Code Form is subject to the terms of the Mozilla Public License, v. 2.0. https://mozilla.org/MPL/2.0/"""
import struct
from pine import Pine
Z=0x505154
F={'pos':(0x60,3),'v':(0x70,3),'a':(0x80,3),'vorn':(0x90,3),'dreh':(0xE0,3),'rad':(0x2F0,4),'last':(0x310,4),'quer':(0x320,4),'laengs':(0x340,4),'grund':(0x354,8),'griff':(0x394,4),'tempo':(0x3D0,1),'gang':(0x3D8,1),'gas':(0x3DC,1),'rpm':(0x3E0,1)}
GANZ={'grund','gang'}
class Auto:
    def __init__(s,p=None): s.p=p or Pine()
    def basis(s):
        z,=struct.unpack('<I',s.p.roh(s.p.anfrage([Z])))
        return z if 0x1000000<z<0x2000000 else 0
    def block(s,b,n=0x540): return s.p.block(b,n)
    def lies(s,b=None):
        b=b or s.basis()
        if not b: return None
        r=s.block(b)
        if r[0x10:0x14]!=b'\x20\xfc\x46\0': return None
        d={}
        for k,(o,n) in F.items():
            w=struct.unpack_from('<%d%s'%(n,'i' if k in GANZ else 'f'),r,o); d[k]=w[0] if n==1 else w
        d['roh']=r; return d
    def alle(s):
        b=s.p.block(0x1000000,0x300000); r=[]; i=b.find(b'\x20\xfc\x46\0')
        while i>=0:
            if i%16==0: r.append(0x1000000+i-0x10)
            i=b.find(b'\x20\xfc\x46\0',i+4)
        return r
