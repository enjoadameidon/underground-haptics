#!/usr/bin/env python3
"""Reads the impact sounds and the list of knock-over objects from YOUR OWN disc image and prepares them for the controller.
Everything stays on your computer (~/.local/share/underground-haptics). Do not share the result: it belongs to the game.
Usage: setup_sounds.py "/path/to/Need for Speed Underground.iso"
This Source Code Form is subject to the terms of the Mozilla Public License, v. 2.0. https://mozilla.org/MPL/2.0/"""
import json, os, re, struct, sys
from concurrent.futures import ProcessPoolExecutor
import numpy as np
import haptik
SR = 45000                                       # one Opus packet (480 samples) is played in 10.667 ms
KLASSEN = 'GARBAGE_BAG SHOPPING_CART METAL_FENCE TRAFFIC_CONE WATER_DRUM OIL_DRUM PARKING_METER ROAD_SIGN_METAL ROAD_SIGN_WOOD MARKET_STALL SANDWICH_BOARD SAW_HORSE METAL_SMALL METAL_BIG WOODBOX TRASHCAN'.split()
STRECKEN = (1001, 1002, 1003, 1005, 1008, 1102, 1103, 1105, 1107, 1201, 1210, 1214)       # together they contain every object type

def h(n):
    x = 0xffffffff
    for c in n.encode(): x = (x * 33 + c) & 0xffffffff
    return x
def ordner(f, lba, n):
    """ISO 9660 directory -> {name: (sector, size)}"""
    f.seek(lba * 2048); b = f.read(n); i = 0; aus = {}
    while i < len(b):
        if not b[i]: i = (i // 2048 + 1) * 2048; continue
        k = b[i + 32]; aus[b[i + 33:i + 33 + k].decode('latin1').split(';')[0].upper()] = struct.unpack_from('<I', b, i + 2)[0], struct.unpack_from('<I', b, i + 10)[0]; i += b[i]
    return aus
class Disc:
    def __init__(s, iso):
        s.iso = iso
        with open(iso, 'rb') as f:
            f.seek(16 * 2048); p = f.read(2048)
            if p[1:6] != b'CD001': sys.exit('This is not a plain .iso image (2048 bytes per sector).')
            wurzel = ordner(f, *struct.unpack_from('<I4xI', p, 158))
            if 'SLES_519.67' not in wurzel: sys.exit('Wrong game or region. Supported: Need for Speed Underground, PAL, SLES-51967.')
            d = ordner(f, *wurzel['NFSUNDER']); s.zd = [d['ZZDATA%d.BIN' % i][0] for i in range(4)]; f.seek(d['ZDIR.BIN'][0] * 2048); s.verz = {e[0]: e for e in struct.iter_unpack('<6I', f.read(d['ZDIR.BIN'][1] // 24 * 24))}
    def lies(s, name):
        e = s.verz[h(name)]
        with open(s.iso, 'rb') as f: f.seek((s.zd[e[1]] + e[2]) * 2048); return f.read(e[4])
def jdlz(d):
    n = struct.unpack_from('<I', d, 8)[0]; o = bytearray(); i = 16; f1 = f2 = 1
    while i < len(d) and len(o) < n:
        if f1 == 1: f1 = d[i] | 0x100; i += 1
        if f2 == 1: f2 = d[i] | 0x100; i += 1
        if f1 & 1:
            if f2 & 1: l = (d[i + 1] | ((d[i] & 0xF0) << 4)) + 3; t = (d[i] & 0xF) + 1
            else: t = (d[i + 1] | ((d[i] & 0xE0) << 3)) + 17; l = (d[i] & 0x1F) + 3
            i += 2
            for _ in range(l): o.append(o[-t])
            f2 >>= 1
        else: o.append(d[i]); i += 1
        f1 >>= 1
    return bytes(o[:n])
def teile(b, i, e):
    while i + 8 <= e:
        k, n = struct.unpack_from('<2I', b, i)
        if n > e - i - 8: return
        yield k, i + 8, n
        if k & 0x80000000: yield from teile(b, i + 8, i + 8 + n)
        i += 8 + n
def strecke(a):
    """Object types of one track: {hash: [name, sound class, mass]} and the set of hashes in use."""
    iso, nr = a; b = jdlz(Disc(iso).lies('TRACKS\\TRACKB%d.LZC' % nr)); K = {h(k): k for k in KLASSEN}; art = {}; da = set()
    for k, i, n in teile(b, 0, len(b)):
        if k == 0x34027: da |= {struct.unpack_from('<I', b, j)[0] for j in range(i + 8, i + n - 111, 112)}
        if k == 0x34026:
            for p in range(i + 8, i + n - 255, 256):
                r = b[p:p + 256]; name = r[:28].split(b'\0')[0].decode('latin1'); m, = struct.unpack_from('<f', r, 0x18); c = K.get(struct.unpack_from('<I', r, 0xd4)[0])
                for w in (name, name.upper()):
                    if c or h(w) not in art: art[h(w)] = [name.replace('ZCS_', '').replace('CS_', ''), c, round(m, 3)]      # a sign has two parts, only one names the sound
    return art, da
def vag(d, n):
    """PlayStation ADPCM -> samples"""
    K = [(0, 0), (60, 0), (115, -52), (98, -55), (122, -60)]; o = np.zeros(len(d) // 16 * 28); a = b = 0.; k = 0
    for i in range(0, len(d) - 15, 16):
        s = d[i] & 15; f = K[min(4, d[i] >> 4)]
        for c in d[i + 2:i + 16]:
            for w in (c & 15, c >> 4): w = ((w ^ 8) - 8) * 4096 >> s; x = max(-32768., min(32767., w + (a * f[0] + b * f[1]) / 64)); b = a; a = x; o[k] = x; k += 1
    return o[:n] / 32768
def marken(b, p):
    M = {}; p += 4
    while True:
        t = b[p]; p += 1
        if t == 0xFF: return M
        if t in (0xFC, 0xFD, 0xFE): continue
        n = b[p]; p += 1
        if n <= 4: M[t] = int.from_bytes(b[p:p + n], 'big')
        p += n
def klaenge(a, welche):
    b = a[a.index(b'BNKl'):]
    for i in welche:
        o, = struct.unpack_from('<I', b, 0x14 + 4 * i); M = marken(b, 0x14 + 4 * i + o); n = M[0x85]; p = M.get(0x88, 0); yield i, vag(b[p:p + (n + 27) // 28 * 16], n), M.get(0x84, 22050)
def neu(x, von, nach):
    n = int(len(x) * nach / von); f = np.fft.rfft(x); g = np.zeros(n // 2 + 1, complex); k = min(len(f), len(g)); g[:k] = f[:k]; return np.fft.irfft(g, n) * n / len(x)
def ende(x, m): m = min(m, len(x)); x = x.copy(); x[-m:] *= np.linspace(1, 0, m); return x
def filter_(x, sr, g): h_ = np.maximum(np.fft.rfftfreq(len(x), 1 / sr), 1); return np.fft.irfft(np.fft.rfft(x) * g(h_), len(x))
def schreibe(ziel, x, sr):
    i = int(np.argmax(np.abs(x) > .12 * np.abs(x).max())); x = x[max(0, i - int(sr * .0009)):]                                  # start exactly on the hit
    t = neu(filter_(x, sr, lambda f: 1 / (1 + (35 / f) ** 4) / (1 + (f / 230) ** 6)), sr, 3000)[:1050]; (ende(t / np.abs(t).max(), 300) * 127).astype('i1').tofile(ziel + '.tief')     # low part goes to the grips
    for k, hoehe in enumerate((.9, .95, 1., 1.06, 1.12)):
        y = filter_(neu(x, sr * hoehe, SR), SR, lambda f: 1 / (1 + (280 / f) ** 4) * (1 + .7 / (1 + (2500 / f) ** 2)))[:int(1.1 * SR)]; y = np.tanh(1.8 * y / np.abs(y).max()) / np.tanh(1.8); (ende(y, int(.12 * SR)) * 30000).astype('<i2').tofile('%s.%d.pcm' % (ziel, k))
def main():
    if len(sys.argv) != 2: sys.exit(__doc__)
    iso = os.path.abspath(sys.argv[1]); d = Disc(iso); ziel = os.path.join(haptik.DATEN, 'live'); os.makedirs(ziel, exist_ok=True)
    W = sorted({int(x[-2:]) for v in json.load(open(os.path.join(haptik.HIER, 'sounds', 'mapping.json'))).values() for x in v}); n = 0
    for i, x, sr in klaenge(d.lies('SOUND\\IG_GLOBAL\\IMPACT_MB.ABK'), W): schreibe(os.path.join(ziel, 'o%02d' % i), x, sr); n += 1
    print(n, 'sounds prepared, reading the tracks (up to a minute) ...', flush=True); art = {}; da = set()
    with ProcessPoolExecutor() as p:
        for a, g in p.map(strecke, [(iso, s) for s in STRECKEN]):
            da |= g
            for k, v in a.items():
                if k not in art or not art[k][1]: art[k] = v
    with open(os.path.join(haptik.DATEN, 'objects.json'), 'w') as f: json.dump({str(k): v for k, v in art.items() if k in da}, f)
    haptik.anlegen(); print(sum(k in da for k in art), 'object types. Done. Settings:', haptik.DATEI)
if __name__ == '__main__': main()
