#!/usr/bin/env python3
"""Underground Haptics: reads live driving data of Need for Speed Underground (PS2, in PCSX2) and turns it into DualSense vibration, trigger effects and speaker sounds.
effekte.py live                       run next to the game until it closes
effekte.py nachspielen FILE FROM TO   play a recording on the controller, without the game
effekte.py pruefen FILE ...           analyse recordings only, the controller stays silent
The game itself is never modified, only read (PINE).
This Source Code Form is subject to the terms of the Mozilla Public License, v. 2.0. https://mozilla.org/MPL/2.0/"""
import math, os, random, struct, subprocess, sys, threading, time
H = os.path.dirname(os.path.abspath(__file__)); WURZEL = os.path.dirname(H); sys.path.insert(0, H)
import haptik
SPIEL = 'SLES-51967'
N = 16 + 0xA00; O = 0x500

RUETTELN = {8: .45, 9: .18, 10: .2, 11: .2, 12: .2, 15: .25, 16: .1, 17: .2, 18: .2, 19: .2, 25: .2, 13: .08, 14: .15}   # Staerke je Untergrund, aus autodaten.json (Pfuetze und Wasser geschaetzt)
WEICH = {8, 9, 13, 14, 15}            # Erde, Kies, Wasser, Gras: dumpf. Der Rest: hart und schnell
def zustand(r, t):
    """Aus dem Speicherblock (ab Auto minus 0x500) die Werte, die wir brauchen. Raeder: vorn links, vorn rechts, hinten rechts, hinten links."""
    g = lambda x, f: struct.unpack_from('<' + f, r, O + x)
    ax, ay, az = g(0x80, '3f'); hx, hy, _ = g(0x90, '3f'); n = math.hypot(hx, hy) or 1.; hx /= n; hy /= n
    return dict(t=t, ort=g(0x60, '3f'), dreh=g(0xD8, 'f')[0], vx=g(0x70, 'f')[0], vy=g(0x74, 'f')[0], hx=hx, hy=hy, vz=g(0x78, 'f')[0], az=az, al=ax * hx + ay * hy, aq=ay * hx - ax * hy, oben=g(0xB8, 'f')[0], rad=g(0x2F0, '4f'), feder=g(0x340, '4f'), last=g(0x310, '4f'), grund=g(0x354, '4i'), rutsch=g(0x374, '8f'),
                raeder=g(0x3CC, 'i')[0], tempo=g(0x3D0, 'f')[0], gang=g(0x3D8, 'i')[0], gas=g(0x3DC, 'f')[0], rpm=g(0x3E0, 'f')[0], nitro=g(0x3F4, 'i')[0] > 0)

class Sprung:
    """Erkennt Abheben und Landen. schritt() liefert Ereignisse: ('ab',), ('land', Dauer), ('schlag', Staerke 0..1, links, rechts)."""
    LUFT = .045                      # so lange muessen alle Raeder weg sein, damit Bodenwellen nicht zaehlen
    def __init__(s): s.weg = None; s.flug = False; s.land = -9.; s.dauer = 0.; s.spitze = 0.; s.t = None
    def schritt(s, z):
        aus = []; t = z['t']
        if s.t is not None and not 0 <= t - s.t < .5: s.__init__()          # Pause, neues Rennen
        s.t = t
        if z['raeder'] == 0 and z['tempo'] > 5:
            if s.weg is None: s.weg = t
            if not s.flug and t - s.weg >= s.LUFT and z['oben'] > .5: s.flug = True; aus.append(('ab',))
        else:
            if s.flug: s.dauer = t - s.weg; s.flug = False; s.land = t; s.spitze = 0.; aus.append(('land', s.dauer))
            s.weg = None
        if 0 <= t - s.land < .25 and z['raeder']:
            k = max(0., min(1., (z['az'] - 5) / 75))         # gemessen: 11 leichter Huepfer, 69 harte Landung
            if k > s.spitze + .04:
                li = z['last'][0] + z['last'][3]; re = z['last'][1] + z['last'][2]; m = max(li, re, .1)
                s.spitze = k; aus.append(('schlag', k, .55 + .45 * max(0, li) / m, .55 + .45 * max(0, re) / m))
        return aus

def stelle(l, q, d):
    """Wo an der Karosserie? l, q: Schub nach vorn und nach links, d: Aenderung der Drehung (+ = links). Zurueck: laengs -1 hinten..1 vorn, quer -1 rechts..1 links.
    Gesucht ist der Punkt am Rand des Autos, an dem dieser Schub genau diese Drehung ergibt."""
    X, Y, TR = 2.1, .9, 1.6; best = (1e9, 0., 0.)                                         # halbe Laenge, halbe Breite, Traegheit je Masse (geschaetzt)
    n = math.hypot(l, q) or 1.
    for i in range(21):
        u = i / 10 - 1
        for x, y, nx, ny in ((1., u, 1, 0), (-1., u, -1, 0), (u, 1., 0, 1), (u, -1., 0, -1)):
            druck = -(l * nx + q * ny) / n                                                  # der Schub muss ins Auto hinein zeigen
            if druck < .15: continue
            f = abs(x * X * q - y * Y * l - d * TR) / n + .25 * (1 - druck)
            if f < best[0]: best = (f, x, y)
    return best[1], best[2]

class Stoss:
    """Aufprall mit Richtung. ('stoss', Staerke 0..1, links, rechts, vorn 0..1 (0 = Heck), schrammen)."""
    ECKE = .27                       # so viel aendert sich die Drehung in einem Spielbild sonst nie (99 Prozent unter .2)
    def __init__(s): s.t = -9.; s.k = 0.; s.alt = None; s.spur = []
    def ort(s, z):
        """(links, rechts, vorn 0..1) aus Schub und Drehung der letzten Spielbilder."""
        L = [x for x in s.spur if z['t'] - x[0] < .06]; d, l, q = (sum(x[i] for x in L) for i in (1, 2, 3))
        if math.hypot(l, q) < .3: l, q = z['al'] / 60, z['aq'] / 60
        x, y = stelle(l, q, d); return max(.06, min(1., 1 + y)), max(.06, min(1., 1 - y)), (x + 1) / 2
    def ecke(s, z, landung):
        """Anstoss an einer Ecke: Das Auto dreht ruckartig und springt etwas zur Seite, die Gesamtkraft bleibt klein."""
        t = z['t']; neu = (z['dreh'], z['vx'], z['vy']); p = s.alt
        if p and neu == p[1]: return None
        s.alt = (t, neu)
        if not p or not 0 < t - p[0] < .06: s.spur = []; return None
        d = neu[0] - p[1][0]; dx, dy = neu[1] - p[1][1], neu[2] - p[1][2]; quer = dy * z['hx'] - dx * z['hy']
        s.spur = s.spur[-5:] + [(t, d, dx * z['hx'] + dy * z['hy'], quer)]
        if t - landung < .35 or not z['raeder']: return None
        if abs(d) < s.ECKE or math.hypot(dx, dy) < .5 * abs(d): return None             # ohne Versatz ist es nur wiederkehrende Haftung
        return min(.6, .25 + .4 * (abs(d) - s.ECKE))
    def schritt(s, z, landung):
        ec = s.ecke(z, landung); m = s.masse(z, landung)
        if m: return m
        if not ec or (z['t'] - s.t < .2 and ec < s.k + .05): return []
        s.k = ec; s.t = z['t']
        return [('stoss', ec, *s.ort(z), False)]
    def masse(s, z, landung):
        a = math.hypot(z['al'], z['aq']); t = z['t']
        if a < 55 or (t - landung < .35 and a < 130) or (z['az'] > .6 * a and a < 130): return []     # normales Fahren bleibt unter 40; Landungen nicht doppelt
        k = min(1., math.log(a / 40) / math.log(25))                                       # 55 leichter Tick, 1000 und mehr volle Wucht
        if t - s.t < .2 and k < s.k + .05: return []
        s.k = k; s.t = t; q = z['aq'] / a
        return [('stoss', k, *s.ort(z), abs(q) > .6 and z['tempo'] > 8)]

class Schleifen:
    """Entlangschleifen an der Wand: Kontakt auf einer Seite, und das Auto wird trotz Gas langsamer. v = (links, rechts) 0..1."""
    def __init__(s): s.seite = 0; s.bis = -9.; s.gang = None; s.ruhe = -9.; s.v = [0., 0.]; s.t = None; s.q = 0.
    def schritt(s, z, E):
        t = z['t']; dt = min(.1, max(0., t - s.t)) if s.t else 0.; s.t = t
        if z['gang'] != s.gang: s.gang = z['gang']; s.ruhe = t + .4                       # beim Schalten fehlt der Schub auch ohne Wand
        fahrt = z['tempo'] > 5 and z['raeder'] > 0; zieht = z['gas'] > .5 and t > s.ruhe
        for e in E:
            if e[0] == 'stoss' and abs(e[2] - e[3]) > .25: s.seite = 0 if e[2] > e[3] else 1; s.bis = t + .22
        if zieht and z['al'] < -3 and abs(z['aq']) > 1.5 and t > s.bis: s.seite = 0 if z['aq'] < 0 else 1; s.bis = t + .15      # sanftes Anlehnen ohne Stoss
        an = fahrt and t < s.bis; sprung = abs(z['aq'] - s.q); s.q = z['aq']
        if an and abs(z['aq']) < 12 and ((zieht and z['al'] < -.4) or (z['gas'] < .1 and sprung > 5)): s.bis = max(s.bis, t + .2)       # liegt noch an
        for i in (0, 1): ziel = (.55 + .45 * min(1., z['tempo'] / 30)) if an and i == s.seite else 0.; s.v[i] += (ziel - s.v[i]) * min(1., dt * (40 if ziel > s.v[i] else 14))

class Lage:
    """Dauerzustaende, geglaettet: Rutschen, Untergrund, Nitro, Gangwechsel, Stillstand."""
    def __init__(s): s.gang = None; s.stand = 0.; s.gew = 0.; s.v = dict(motor=0., rpm=0., rl=0., rr=0., gl=0., gr=0., weich=0., nitro=0., tempo=0.); s.durch = s.block = False; s.t = None
    def schritt(s, z):
        aus = []; t = z['t']; dt = min(.1, max(0., t - s.t)) if s.t else 0.; s.t = t; v = z['tempo']; boden = z['raeder'] > 0
        if s.gang is not None and z['gang'] != s.gang and z['gang'] > 1 and v > 2: aus.append(('gang',))
        if aus: s.gew *= .35
        s.gew += (z['gas'] - s.gew) * min(1., dt / (1.3 if z['gas'] > s.gew else .25)); zug = max(0., z['gas'] - s.gew)
        s.gang = z['gang']; s.stand = s.stand + dt if v < 1 and z['gas'] < .05 else 0.
        R = [math.hypot(z['rutsch'][2 * i], z['rutsch'][2 * i + 1]) if boden else 0. for i in range(4)]
        ru = lambda *i: max(0., min(1., (max(R[j] for j in i) - 1.) / 13))
        gr = lambda *i: max(RUETTELN.get(z['grund'][j], 0.) for j in i) * min(1., v / 14) if boden else 0.
        ziel = dict(motor=0. if s.stand > 1.5 or not boden else (.055 + .055 * z['gas'] + .2 * zug) * (.5 + .5 * min(1., z['rpm'] / 7500)), rpm=max(0., min(1., (z['rpm'] - 700) / 7500)), rl=ru(0, 3), rr=ru(1, 2), gl=gr(0, 3), gr=gr(1, 2),
                    weich=1. if any(g in WEICH for g in z['grund']) else 0., nitro=float(z['nitro']), tempo=v)
        for k, w in ziel.items(): s.v[k] += (w - s.v[k]) * min(1., dt * (25 if w > s.v[k] else 12))
        laengs = max(abs(z['rutsch'][2 * i]) for i in range(4))
        s.durch = boden and z['gas'] > .3 and laengs > (2. if s.durch else 4.)               # Raeder drehen durch
        s.block = boden and z['gas'] < .1 and v > 4 and z['al'] < -3 and (laengs > (1.5 if s.block else 3.) or min(abs(x) for x in z['rad']) < 1)   # Raeder blockieren
        return aus

def koerper(t, k, vorn, landung, rau):
    """Ein Schlag aus einem Guss: Anschlag (Ton faellt schnell ab), voller Druck, dann ein Nachschwingen des Aufbaus."""
    hoch, tief, halt, ab, nach = (120, 40, .07 + .08 * k, 13 - 6 * k, .21) if landung else (105 + 65 * vorn, 42 + 16 * vorn, .045 + .06 * k, 17 - 8 * k, .17)
    ph = 2 * math.pi * (tief * t + (hoch - tief) * .018 * (1 - math.exp(-t / .018)))
    w = (1. + .9 * k if landung else 1.9) * (1. if t < halt else math.exp(-(t - halt) * ab)) * (math.sin(ph) + (0. if landung else .55 * rau * math.exp(-t * 14)))
    if t > nach: u = t - nach; w += (.75 if landung else .5) * k * min(1., u / .02) * math.exp(-u * 10) * math.sin(2 * math.pi * (30 if landung else 38) * u)
    return w

class Klang:
    """Rechnet die Vibration: 3000 Werte je Sekunde, links und rechts."""
    def __init__(s, staerke): s.b = staerke / 5 * 1.9; s.ph = s.pn = s.pg = 0.; s.flug = False; s.boden = 1.; s.S = []; s.T = []; s.klick = s.gang = 9.; s.tn = 0.; s.rp = [0., 0.]; s.rz = [0., 0.]; s.kratz = [0., 0.]; s.f = [0., 0.]; s.zuf = random.Random(1)
    def ereignis(s, e):
        if e[0] == 'ab': s.flug = True; s.klick = 0.
        elif e[0] == 'land': s.flug = False
        elif e[0] == 'gang': s.gang = 0.
        elif e[0] == 'dumpf': s.T = s.T[-4:] + [[e[1], -int(Blech.VERSATZ * 3000), e[2], e[3]]]
        elif e[0] in ('schlag', 'stoss'):
            h = .5 + .55 * e[1] if e[0] == 'schlag' else .12 + 1.5 * e[1] if len(e) > 6 else .78 + .4 * e[1]; neu = [h * e[2], h * e[3], -Blech.VERSATZ if len(e) > 6 else 0., e[1], e[0], e[4] if e[0] == 'stoss' else 1.]
            if s.S and s.S[-1][4] == e[0] and s.S[-1][2] < .06: a = s.S[-1]; a[0] = max(a[0], neu[0]); a[1] = max(a[1], neu[1]); a[3] = max(a[3], e[1])       # derselbe Schlag, nur staerker
            else: s.S = s.S[-2:] + [neu]
    def reib(s, i, tp):
        """Blech an der Wand: rauer, kraeftiger Druck, der unregelmaessig greift und wieder loslaesst."""
        s.rp[i] += 2 * math.pi * (58 + min(40., tp) * .7 + 30 * s.rz[i]) / 3000; s.rz[i] += (s.zuf.uniform(-1, 1) - s.rz[i]) * .02 if s.zuf.random() < .5 else 0.
        griff = .62 + 2.6 * s.rz[i]; return max(.3, min(1., griff)) * (1.1 * math.sin(s.rp[i]) + 1.5 * s.f[i])
    def stueck(s, v, n=32):
        d = bytearray(); v = v or {}; g = v.get; mo, rpm, ni, we, tp = g('motor', 0.), g('rpm', 0.), g('nitro', 0.), g('weich', 0.), g('tempo', 0.); ru = (g('rl', 0.), g('rr', 0.)); gr = [x / (1 + 1.5 * x * x) for x in (g('gl', 0.), g('gr', 0.))]; sch = (g('sl', 0.), g('sr', 0.)); frei = 1. - .85 * max(sch); D = 1 / 3000
        fg = (26 if we > .5 else 48) + min(40, tp) * .6
        for _ in range(n):
            s.boden += ((0. if s.flug else 1.) - s.boden) * (.012 if s.flug else .004); s.klick += D; s.gang += D; s.tn = s.tn + D if ni > .1 else 0.
            s.ph += 2 * math.pi * (24 + 50 * rpm) * D; s.pn += 2 * math.pi * (62 + 8 * math.sin(s.ph * .11)) * D; s.pg += 2 * math.pi * fg * D
            alle = mo * (math.sin(s.ph) + .3 * math.sin(s.ph / 2)) * s.boden + ni * .55 * (.35 + .65 * math.exp(-s.tn / .7)) * s.boden * math.sin(s.pn)
            if s.klick < .06: alle += .3 * math.exp(-s.klick * 90) * math.sin(2 * math.pi * 110 * s.klick)
            if s.gang < .12: alle += 1.7 * math.exp(-s.gang * 30) * math.sin(2 * math.pi * 65 * s.gang)
            for x in s.S: x[2] += D
            leise = 1. - max([.97 * min(1., math.exp(((.24 if x[4] == 'schlag' else .2) + .2 * x[3] - x[2]) * 9)) for x in s.S if 0 <= x[2] < .9], default=0.)      # ein Schlag verdraengt kurz alles andere
            for i in (0, 1):
                r = s.zuf.uniform(-1, 1); s.f[i] += (r - s.f[i]) * .22                       # koerniges Rauschen fuer Reifen, Boden und Blech
                w = alle + ru[i] * (1.6 * s.f[i] + .42 * math.sin(s.pn * 1.35 + 2.5 * s.f[i])) + gr[i] * s.boden * (2.3 * math.sin(s.pg + i * 1.7) + 2.3 * s.f[i])
                w = w * frei + sch[i] * s.reib(i, tp)
                w *= leise
                for x in s.S:
                    t = x[2]
                    if not 0 <= t < .9: continue
                    w += x[i] * koerper(t, x[3], x[5], x[4] == 'schlag', s.f[i])
                for x in s.T:
                    if 0 <= x[1] < len(x[0]): w += x[0][x[1]] * x[2 + i]
                w *= s.b; d.append(int((w if abs(w) < .6 else math.copysign(.6 + .4 * math.tanh((abs(w) - .6) / .4), w)) * 120) & 255)
            for x in s.T: x[1] += 1
            s.kratz[0] *= .9985; s.kratz[1] *= .9985
        s.T = [x for x in s.T if x[1] < len(x[0])]
        return bytes(d)

class Trigger(threading.Thread):
    """R2 und L2. Ein eigener Faden schickt immer nur den neuesten Wunsch je Seite, damit nichts durcheinanderkommt."""
    def __init__(s, w, echt=True):
        super().__init__(daemon=True); s.w = w; s.echt = echt; s.soll = {'right': haptik.gas(w), 'left': haptik.bremse(w)}; s.ist = {}; s.bis = {'right': 0., 'left': 0.}; s.luft = False; s.halt = threading.Event(); s.zahl = 0
    def ruck(s, seite, k, t, dauer):
        if s.w['ruck']: s.soll[seite] = ['trigger', seite, 'vibration', 0, max(1, min(8, round(s.w['ruck'] * (.6 + 1.6 * k)))), 30]; s.bis[seite] = t + dauer
    def ereignis(s, e, t):
        if e[0] == 'ab': s.luft = True
        elif e[0] == 'land': s.luft = False
        elif e[0] == 'schlag' and e[1] > .5: (s.ruck('left', e[1] * .6, t, .1 + .1 * e[1]), s.ruck('right', e[1] * .6, t, .1 + .1 * e[1]))
        elif e[0] == 'stoss':
            if e[4] > .6 and e[2] > .5: s.ruck('left', max(.4, e[1]), t, .14 + .15 * e[1])           # L2 = vorn links
            if e[4] > .6 and e[3] > .5: s.ruck('right', max(.4, e[1]), t, .14 + .15 * e[1])          # R2 = vorn rechts
    def takt(s, t, lage):
        if abs(s.bis['right'] - t) > 2: s.bis['right'] = 0.
        if t >= s.bis['right']: s.soll['right'] = haptik.trigger('right', 'widerstand', 1, 5) if s.luft else ['trigger', 'right', 'vibration', 1, 1, 45] if lage.durch else haptik.gas(s.w)
        if t >= s.bis['left']: s.soll['left'] = ['trigger', 'left', 'vibration', 2, 2, 16] if lage.block else haptik.bremse(s.w)
    def run(s):
        while not s.halt.wait(.008):
            for seite in ('right', 'left'):
                a = s.soll[seite]
                if a != s.ist.get(seite):
                    s.ist[seite] = a; s.zahl += 1
                    if s.echt: subprocess.run(['dualsensectl', *map(str, a)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=3)
        if s.echt: subprocess.run(['dualsensectl', 'trigger', 'both', 'off'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=3)      # wie haptik.py beim Spielende

class Blech:
    """Mischt die Geraeusche fuer den Lautsprecher im Controller waehrend der Fahrt: bis zu sechs gleichzeitig, jedes Mal etwas andere Hoehe, lauter mit dem Tempo."""
    ORDNER = (os.path.join(haptik.DATEN, 'live'), os.path.join(WURZEL, 'sounds', 'cc0')); ARTEN = {'krach': ('metal_slam_01', 'metal_sheet_06')}; N = 480; NACH = 1900        # so viele Takte (20 s) bleibt der Lautsprecher danach wach, sonst verschluckt er den Anschlag
    VERSATZ = .0069                          # so viel spaeter kommt der Ton durch die Verpackung heraus, die Griffe warten darauf
    def __init__(s):
        import json, array, ctypes
        s.alle = {}; s.tief = {}; s.p = []; s.n = 0; s.wahl = {}; s.reihe = {}; s.stand = None; s.w = {}; s.zeit = -9.; s.nach = 0; s.hoehe = {}; s.array = array; s.ct = ctypes; s.enc = None
        try: s.wahl = json.load(open(os.path.join(WURZEL, 'sounds', 'mapping.json')))
        except (OSError, ValueError): pass
        for n in {x for v in s.ARTEN.values() for x in v} | {x for v in s.wahl.values() for x in v}:
            b = os.path.join(s.ORDNER[0 if n.startswith('original/') else 1], os.path.basename(n))
            try:
                s.alle[n] = [array.array('h', open('%s.%d.pcm' % (b, k), 'rb').read()) for k in range(5)]; s.tief[n] = [x / 127 for x in array.array('b', open(b + '.tief', 'rb').read())]
            except OSError: s.alle.pop(n, None)
        try:
            o = s.o = ctypes.CDLL('libopus.so.0'); o.opus_encoder_create.restype = ctypes.c_void_p; s.enc = ctypes.c_void_p(o.opus_encoder_create(48000, 2, 2048, None)); s.puf = ctypes.create_string_buffer(1500)
            for k, v in ((4002, 160000), (4006, 0), (4010, 5), (11002, 1001)): o.opus_encoder_ctl(s.enc, k, ctypes.c_int(v))
        except (OSError, AttributeError): s.enc = None
        s.werte()
    def werte(s):
        """Lautstaerken aus der Einstellungsdatei, Aenderungen gelten sofort."""
        try: m = os.stat(haptik.DATEI).st_mtime_ns
        except OSError: m = 0
        if m != s.stand: s.stand = m; s.w = haptik.Profile().werte(SPIEL)
    def an(s, namen, art, stufe, tempo):
        """Klaenge einer Art der Reihe nach wie im Spiel, Hoehe nie zweimal gleich. Gibt den dumpfen Anteil fuer die Griffe zurueck."""
        if not namen: return None
        i = s.reihe[art] = (s.reihe.get(art, -1) + 1) % len(namen); n = namen[i]
        if n not in s.alle: return None
        if stufe and s.enc:
            h = s.hoehe[n] = random.choice([x for x in range(5) if x != s.hoehe.get(n)]); laut = 10 ** (-(10 - stufe) * 2 / 20) * (.25 + .9 * min(1., abs(tempo) / 36)) * random.uniform(.9, 1.08)      # 30 km/h gut 40 Prozent, ab 130 voll
            s.p = s.p[-5:] + [[s.alle[n][h], 0, laut]]; s.zeit = time.monotonic()
        return s.tief[n]
    def ding(s, art, tempo=30.): return s.an(s.wahl.get(art, ()), art, s.w['dinge'], tempo)
    def spiel(s, art, tempo=30.):
        if s.w['zusammen'] and time.monotonic() - s.zeit > .35: s.an(s.ARTEN.get(art, ()), art, s.w['zusammen'], tempo)
    def mische(s):
        m = [0.] * s.N
        for v in s.p:
            x = v[0][v[1]:v[1] + s.N]; g = v[2]; v[1] += s.N
            if len(x) < s.N: x.extend([0] * (s.N - len(x)))
            m = [a + b * g for a, b in zip(m, x)]
        s.p = [v for v in s.p if v[1] < len(v[0])]
        if max(m) > 17000 or min(m) < -17000: m = [a if -17000 < a < 17000 else math.copysign(17000 + 10000 * math.tanh((abs(a) - 17000) / 10000), a) for a in m]      # weich begrenzen statt knacken
        return m
    def takt(s):
        s.n += 1
        if s.n % 94 == 0: s.werte()
        if s.p: s.nach = s.NACH
        elif s.nach <= 0: return b'\0' + bytes(200)
        else: s.nach -= 1
        m = s.mische() if s.p else [0.] * s.N; d = s.array.array('h', bytes(4 * s.N)); d[0::2] = d[1::2] = s.array.array('h', [int(a) for a in m])
        n = s.o.opus_encode(s.enc, d.tobytes(), s.N, s.puf, 200)
        return b'\1' + s.puf.raw[:200] if n == 200 else b'\0' + bytes(200)

class Dinge:
    """Umfahrbare Gegenstaende der geladenen Strecke: steht als Liste im Speicher des Spiels (Block 0x34027, je 112 Byte)."""
    def __init__(s):
        import json
        s.kopf = None; s.netz = {}; s.weg = set(); s.vor = None; s.erst = True; s.pine = None
        try: s.art = {int(k): v for k, v in json.load(open(os.path.join(haptik.DATEN, 'objects.json'))).items()}
        except (OSError, ValueError): s.art = {}
    FEST = 0x5047DC                          # feste Zeiger im Spiel: +0 Topf der bewegten Dinge, +8 Liste, +12 Anzahl
    def echt(s, pine, z):
        """Fragt das Spiel selbst: Ein Ding ist umgefahren, wenn es nicht mehr an seinem Platz liegt."""
        topf, _, liste, n = struct.unpack('<4I', pine.roh(pine.anfrage([s.FEST + 4 * i for i in range(4)])))
        if not (0x600000 < topf < 0x2000000 and 0x600000 < liste < 0x2000000 and 0 < n < 2000): s.kopf = None; return []
        if s.kopf != (topf, liste, n):
            k = pine.block(topf & ~7, 56); o = topf & 7; zahl, gr = struct.unpack_from('<2I', k, o + 36)
            if gr != 1232 or not 0 < zahl <= 64: s.kopf = None; return []
            b = pine.block(liste & ~7, n * 112 + 8)[liste & 7:]; s.ding = [(struct.unpack_from('<I', b, 112 * i)[0], struct.unpack_from('<3f', b, 112 * i + 96)) for i in range(n)]
            s.frage = pine.anfrage([topf + 0x30 + 1232 * i + o for i in range(zahl) for o in (0x170, 0x490, 0x494, 0x498)]); s.weg = set(); s.erst = True; s.kopf = (topf, liste, n)
        d = pine.roh(s.frage); aus = []
        for i in range(0, len(d), 16):
            p, x, y, h = struct.unpack_from('<I3f', d, i); j, rest = divmod(p - liste, 112)
            if rest or not 0 <= j < n: continue
            art, (X, Y, H) = s.ding[j]; ab = math.dist((x, y, h), (X, Y, H))
            if not ab > .12: s.weg.discard(j); continue                      # steht (wieder)
            if j in s.weg: continue
            s.weg.add(j)
            if s.erst or ab > 15: continue                                   # lag schon da
            dx, dy = X - z['ort'][0], Y - z['ort'][1]; l = dx * z['hx'] + dy * z['hy']; q = dy * z['hx'] - dx * z['hy']
            if math.hypot(dx, dy) < 6.5: aus.append(s.ereignis(art, l, q, z))       # sonst war es ein Gegner
        s.erst = False; return aus[:3]
    def ereignis(s, art, l, q, z):
        name, klang, m = s.art.get(art, ('?', 'METAL_SMALL', .1)); q = max(-1., min(1., q)); k = min(.3, .05 + .3 * math.sqrt(min(1., m))) * (.35 + .65 * min(1., abs(z['tempo']) / 30))
        return 'ding', k, max(.1, min(1., 1 + q)), max(.1, min(1., 1 - q)), 1. if l > 0 else 0., False, klang or 'METAL_SMALL', name
    def fuelle(s, b):
        for j in range(0, len(b) - 111, 112):
            h, = struct.unpack_from('<I', b, j); rad, = struct.unpack_from('<f', b, j + 8); a = struct.unpack_from('<3f', b, j + 16); c = struct.unpack_from('<3f', b, j + 96)
            d = (j, h, max(.15, min(.9, rad)), {(a[0], a[1]), (c[0], c[1])}, c[2])
            for x, y in d[3]: s.netz.setdefault((int(x // 8), int(y // 8)), []).append(d)
    def schritt(s, z):
        if s.pine: return s.echt(s.pine, z)
        x, y, hoch = z['ort']; v = s.vor                                      # Aufnahme ohne Spiel: nur nach Lage geschaetzt; s.vor = (x, y)
        if v and math.hypot(x - v[0], y - v[1]) > 40: s.weg = set()                       # Neustart oder zurueckgesetzt: alles steht wieder
        if abs(z['tempo']) < 2 or not s.netz: return []
        aus = []; X, Y = int(x // 8), int(y // 8); vor = abs(z['tempo']) * .03
        for i in (X - 1, X, X + 1):
            for k in (Y - 1, Y, Y + 1):
                for d in s.netz.get((i, k), ()):
                    if d[0] in s.weg or abs(d[4] - hoch) > 3: continue
                    for px, py in d[3]:
                        l = (px - x) * z['hx'] + (py - y) * z['hy']; q = (py - y) * z['hx'] - (px - x) * z['hy']
                        if abs(q) < .92 + d[2] and -2.1 - d[2] < l < 2.1 + d[2] + vor:
                            s.weg.add(d[0]); aus.append(s.ereignis(d[1], l, q, z)); break
        return aus[:3]
UMFELD = Dinge()

class Ausgabe(threading.Thread):
    """Schickt die Vibration im festen Takt an den Controller."""
    def __init__(s, klang): super().__init__(daemon=True); s.k = klang; s.z = None; s.neu = []; s.halt = threading.Event(); s.fehler = ''; s.spaet = 0; s.blech = Blech()
    def run(s):
        ziel = haptik.funk()
        if not ziel: s.fehler = 'No DualSense connected over Bluetooth'; return
        try: a = os.open(ziel, os.O_WRONLY); p = subprocess.Popen([os.path.join(WURZEL, 'build', 'dualsense-sender')], stdin=subprocess.PIPE, stdout=a, bufsize=0)
        except OSError as e: s.fehler = str(e); return
        os.close(a); t0 = time.monotonic(); n = 0; T = 32 / 3000
        try:
            while not s.halt.is_set() and p.poll() is None:
                while s.neu:
                    e = s.neu.pop(0); v = abs((s.z or {}).get('tempo', 30.))
                    if e[0] == 'ding':                                       # Scheppern in den Lautsprecher, der dumpfe Teil des Geraeuschs in die Griffe
                        x = s.blech.ding(e[6], v); s.k.ereignis(('stoss',) + e[1:6] + ('ding',)); st = .1 + 1.5 * e[1]
                        if x: s.k.ereignis(('dumpf', x, st * e[2], st * e[3]))
                        continue
                    s.k.ereignis(e)
                    if e[0] == 'stoss' and e[1] > .45: s.blech.spiel('krach', v)
                b = s.blech.takt(); p.stdin.write(b[:1] + s.k.stueck(s.z) + b[1:]); n += 1; w = t0 + (n - 3) * T - time.monotonic()
                if w > 0: time.sleep(w)
                elif w < -.05: s.spaet += 1; t0 -= w
            p.stdin.write(bytes(265 * 6)); time.sleep(.08)
        except OSError: s.fehler = 'Controller disconnected'
        finally: p.kill(); p.wait()

def lies(datei):
    """Aufnahme lesen, auch gepackt (.gz) und auch, wenn sie mittendrin abgebrochen wurde."""
    import gzip
    with (gzip.open if datei.endswith('.gz') else open)(datei, 'rb') as f:
        while True:
            try: b = f.read(N)
            except EOFError: return
            if len(b) < N: return
            yield struct.unpack_from('<d', b)[0], b[16:]

class Mitschrift:
    """Schreibt jede Fahrt gepackt nach fahrten/. Je Sitzung eine Datei; beim naechsten Start bleibt nur die vorige liegen. Fehler stoeren die Effekte nie."""
    ORDNER = os.path.join(haptik.DATEN, 'drives')
    def __init__(s): s.f = None; s.n = 0; s.aus = not os.environ.get('UH_RECORD')
    def schreibe(s, d):
        if s.aus: return
        try:
            if s.f is None:
                import gzip
                os.makedirs(s.ORDNER, exist_ok=True); alle = sorted(x for x in os.listdir(s.ORDNER) if x.startswith('fahrt-') and x.endswith('.bin.gz'))
                while len(alle) > 1: os.unlink(os.path.join(s.ORDNER, alle.pop(0)))
                s.f = gzip.open(os.path.join(s.ORDNER, time.strftime('fahrt-%Y-%m-%d-%H%M%S.bin.gz')), 'wb', compresslevel=1)
            s.f.write(d); s.n += 1
            if s.n % 600 == 0: s.f.flush()
        except OSError: s.aus = True
    def zu(s):
        try: s.f and s.f.close()
        except OSError: pass

class Spiel:
    """Alle Erkennungen zusammen."""
    def __init__(s): s.sp = Sprung(); s.st = Stoss(); s.la = Lage(); s.sl = Schleifen()
    def schritt(s, z):
        E = s.sp.schritt(z) + s.st.schritt(z, s.sp.land); s.sl.schritt(z, E); E += s.la.schritt(z); s.la.v['sl'], s.la.v['sr'] = s.sl.v; return E

def lauf(quelle, ausgeben=True, laut=True):
    """quelle liefert (Zeit, Block oder None)."""
    w = haptik.Profile().werte(SPIEL); s = Spiel(); a = Ausgabe(Klang(w['brummen'])); tr = Trigger(w, ausgeben); anz = {}; tr.start()
    if ausgeben: a.start()
    try:
        for t, r in quelle:
            if a.fehler: print(a.fehler); break
            if r is None: a.z = None; tr.luft = False; tr.takt(t, Lage()); continue
            z = zustand(r, t); E = s.schritt(z) + UMFELD.schritt(z); a.z = dict(s.la.v)
            for e in E:
                a.neu.append(e); tr.ereignis(e, t); anz[e[0]] = anz.get(e[0], 0) + 1
                if laut: print('%.2f' % t, *[round(x, 2) if isinstance(x, float) else x for x in e], flush=True)
            tr.takt(t, s.la)
    finally: a.halt.set(); tr.halt.set(); tr.join(4); a.is_alive() and a.join(2)
    return anz, 'late', a.spaet, 'Trigger', tr.zahl

def start():
    if not os.path.exists(os.path.join(WURZEL, 'build', 'dualsense-sender')): sys.exit('Run "make" first.')
    if not haptik.funk(): sys.exit('No DualSense found. It must be connected over Bluetooth, not by cable.')
    if not os.path.exists(os.path.join(haptik.DATEN, 'objects.json')): print('No sounds yet: run src/setup_sounds.py with your own disc image.')
    haptik.anlegen(); print('Waiting for the game. Stop with Ctrl+C.', flush=True)

def live():
    from auto import Auto
    import atexit
    a = None; rec = Mitschrift(); atexit.register(rec.zu); weg = time.monotonic(); war = False; alt = None; still = 0.
    while True:
        t = time.time()
        try:
            if not a:
                a = Auto(); k = a.p.kennung()
                if k and k != SPIEL: sys.exit('Unsupported game: %s. Only %s (PAL) works.' % (k, SPIEL))
            b = a.basis(); r = a.block(b - O, 0xA00) if b else None; weg = time.monotonic(); war = True
            if r and r[O + 0x10:O + 0x14] != b'\x20\xfc\x46\0': r = None
        except (OSError, EOFError):
            a = None; r = None
            if time.monotonic() - weg > (3 if war else 900): return           # Spiel ist zu
            time.sleep(.5)
        p = r and r[O + 0x60:O + 0x8C] + r[O + 0x2F0:O + 0x350] + r[O + 0x3D0:O + 0x3E4]       # nur die Fahrphysik, andere Felder zaehlen auch in der Pause
        frisch = p != alt
        if p != alt: alt = p; still = time.monotonic()
        elif r and time.monotonic() - still > .2: r = None       # Pause: nichts bewegt sich, Controller still
        UMFELD.pine = a and a.p
        if r and frisch: rec.schreibe(struct.pack('<dII', t, b, 0) + r)
        yield t, r
        time.sleep(.008 if r else .2)

def nachspielen(datei, von, bis):
    t0 = s0 = None
    for t, r in lies(datei):
        t0 = t0 or t
        if not von <= t - t0 <= bis: continue
        if s0 is None: s0 = time.time() - t
        time.sleep(max(0, s0 + t - time.time())); yield t, r

if __name__ == '__main__':
    import signal; signal.signal(signal.SIGTERM, lambda *_: sys.exit(0)); signal.signal(signal.SIGINT, lambda *_: sys.exit(0)); m = sys.argv[1:2]
    if m == ['live']: start(); print(lauf(live()))
    elif m == ['nachspielen'] and len(sys.argv) == 5: print(lauf(nachspielen(sys.argv[2], float(sys.argv[3]), float(sys.argv[4]))))
    elif m == ['pruefen']:
        haptik.ctl = None
        for f in sys.argv[2:]:
            import collections
            s = Spiel(); t0 = None; c = collections.Counter(); n = 0
            for t, r in lies(f):
                t0 = t0 or t; z = zustand(r, t); n += 1
                for e in s.schritt(z): c[e[0]] += 1
                v = s.la.v; c.update({k: 1 for k, x in (('rutschen', max(v['rl'], v['rr']) > .15), ('untergrund', max(v['gl'], v['gr']) > .03), ('nitro', v['nitro'] > .5), ('durchdrehen', s.la.durch), ('blockieren', s.la.block), ('still', v['motor'] < .01)) if x})
            print(os.path.basename(f), {k: (x if k in ('ab', 'land', 'schlag', 'stoss', 'gang') else '%.0f%%' % (100 * x / n)) for k, x in c.items()})
    else: sys.exit(__doc__)
