#!/usr/bin/env python3
"""Prepares PCSX2: switches PINE on and gives the game its own controller profile without the emulator's rumble (otherwise it blocks the haptics).
setup_pcsx2.py [undo]     Changed files are backed up next to the original as *.before-haptics
This Source Code Form is subject to the terms of the Mozilla Public License, v. 2.0. https://mozilla.org/MPL/2.0/"""
import os, re, shutil, subprocess, sys
NAME = 'Underground-Haptics'; SPIEL = 'SLES-51967_FDA10318.ini'
ORTE = [os.path.join(os.environ.get('XDG_CONFIG_HOME') or os.path.expanduser('~/.config'), 'PCSX2')]
def lies(p):
    try: return open(p, encoding='utf-8').read()
    except OSError: return ''
def schreibe(p, s):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    if os.path.exists(p) and not os.path.exists(p + '.before-haptics'): shutil.copy2(p, p + '.before-haptics')
    with open(p + '.new', 'w', encoding='utf-8') as f: f.write(s)
    os.replace(p + '.new', p)
def setze(s, teil, feld, wert):
    """Set one value in an ini text and keep everything else exactly as it is."""
    m = re.search(r'(?m)^\[%s\][ \t]*$' % re.escape(teil), s)
    if not m: return s.rstrip('\n') + ('\n\n' if s.strip() else '') + '[%s]\n%s = %s\n' % (teil, feld, wert)
    n = re.search(r'(?m)^\[', s[m.end():]); e = m.end() + n.start() if n else len(s); t = s[m.end():e]; zeile = '%s = %s' % (feld, wert)
    t2, k = re.subn(r'(?m)^%s[ \t]*=.*$' % re.escape(feld), lambda _: zeile, t)
    return s[:m.end()] + (t2 if k else '\n' + zeile + t) + s[e:]
def profil(s):
    """The user's own button mapping, with both rumble motors switched off."""
    aus = []; an = False
    for z in s.split('\n'):
        k = re.match(r'\[(.+)\]\s*$', z)
        if k: an = k[1] == 'InputSources' or re.fullmatch(r'Pad\d*|USB\d', k[1]) is not None
        if an and not re.match(r'(Large|Small)Motor\s*=', z): aus.append(z)
    t = '\n'.join(aus) + '\n'
    for f in ('LargeMotorScale', 'SmallMotorScale'): t = setze(t, 'Pad1', f, 0)
    return t
def main():
    ort = next((o for o in ORTE if os.path.exists(os.path.join(o, 'inis', 'PCSX2.ini'))), None)
    if not ort: sys.exit('PCSX2 settings not found. Start PCSX2 once, set up your controller, then run this again.')
    if subprocess.run(['pgrep', '-x', 'pcsx2-qt'], stdout=subprocess.DEVNULL).returncode == 0 and not os.environ.get('UH_TEST'): sys.exit('PCSX2 is running and would overwrite the settings. Close it and run this again.')
    haupt, spiel, prof = os.path.join(ort, 'inis', 'PCSX2.ini'), os.path.join(ort, 'gamesettings', SPIEL), os.path.join(ort, 'inputprofiles', NAME + '.ini')
    if sys.argv[1:] == ['undo']:
        s = lies(spiel)
        if NAME in s: schreibe(spiel, re.sub(r'(?m)^InputProfileName[ \t]*=[ \t]*%s[ \t]*\n?' % NAME, '', s))
        if os.path.exists(prof): os.unlink(prof)
        print('PCSX2: controller profile removed (PINE stays on, switch it off in the advanced settings if you like).'); return
    s = lies(haupt); schreibe(haupt, setze(s, 'EmuCore', 'EnablePINE', 'true')); schreibe(prof, profil(s)); schreibe(spiel, setze(lies(spiel), 'EmuCore', 'InputProfileName', NAME)); print('PCSX2 is set up.')
if __name__ == '__main__': main()
