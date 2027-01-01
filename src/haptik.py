"""Settings, trigger commands and controller lookup.
This Source Code Form is subject to the terms of the Mozilla Public License, v. 2.0. https://mozilla.org/MPL/2.0/"""
import glob, json, os, subprocess
HIER = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATEN = os.path.join(os.environ.get('XDG_DATA_HOME') or os.path.expanduser('~/.local/share'), 'underground-haptics')
DATEI = os.path.join(os.environ.get('XDG_CONFIG_HOME') or os.path.expanduser('~/.config'), 'underground-haptics.json')
ARTEN = ('aus', 'widerstand', 'abzug', 'rattern')
# public name -> (internal name, default, allowed range or values)
FELDER = {'vibration': ('brummen', 5, (0, 10)), 'sound_objects': ('dinge', 8, (0, 10)), 'sound_crashes': ('zusammen', 0, (0, 10)), 'trigger_kick': ('ruck', 3, (0, 8)),
          'gas_strength': ('gasStaerke', 4, (1, 8)), 'gas_start': ('gasAb', 2, (0, 9)), 'brake_strength': ('bremseStaerke', 6, (1, 8)), 'brake_start': ('bremseAb', 3, (0, 9))}
class Profile:
    """Reads the settings file; anything missing or invalid falls back to the default."""
    def werte(self, _=''):
        try: roh = json.load(open(DATEI))
        except (OSError, ValueError): roh = {}
        w = {'gasArt': 'widerstand', 'bremseArt': 'widerstand'}
        for k, (innen, normal, (a, b)) in FELDER.items():
            v = roh.get(k) if isinstance(roh, dict) else None; w[innen] = max(a, min(b, v)) if isinstance(v, int) and not isinstance(v, bool) else normal
        return w
def anlegen():
    if not os.path.exists(DATEI):
        os.makedirs(os.path.dirname(DATEI), exist_ok=True)
        with open(DATEI, 'w') as f: json.dump({k: v[1] for k, v in FELDER.items()}, f, indent=2)
def trigger(seite, art, staerke, ab):
    if art == 'widerstand': return ['trigger', seite, 'feedback', ab, staerke]
    return ['trigger', seite, 'off']
def gas(w): return trigger('right', w['gasArt'], w['gasStaerke'], w['gasAb'])
def bremse(w): return trigger('left', w['bremseArt'], w['bremseStaerke'], w['bremseAb'])
def ctl(args):
    try: return subprocess.Popen(['dualsensectl', *map(str, args)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError: return None
def funk():
    """hidraw device of a DualSense or DualSense Edge connected over Bluetooth."""
    h = sorted(x for p in ('0CE6', '0DF2') for x in glob.glob('/sys/devices/virtual/misc/uhid/0005:054C:%s.*/hidraw/hidraw*' % p)); return '/dev/' + os.path.basename(h[0]) if h else ''
