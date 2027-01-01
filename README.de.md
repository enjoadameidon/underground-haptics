# Underground Haptics

**Need for Speed Underground (PS2) im DualSense spüren.** Aus den echten Fahrdaten des laufenden Spiels werden feine Vibration, Trigger-Effekte und Ton aus dem Controller.

🇬🇧 [English](README.md)

Die Idee: **Der Controller ist die Karosserie.** Schrammst du links an der Wand, schrammt es im linken Griff. Fährst du ein Schild um, scheppert es in deiner Hand.

## Was es macht

- **Stöße** dort, wo sie passieren: links, rechts, vorn oder hinten, vom leichten Antippen bis zum harten Aufprall
- **Umfahrbare Dinge**: Schilder, Zäune, Hütchen und Tonnen spielen das Originalgeräusch des Spiels über den Controller, lauter mit dem Tempo. Der dumpfe Teil geht in die Griffe, bei schweren Dingen stärker
- **Fahren**: Bordsteine, Kies, Rutschen, Schrammen an der Wand, Sprünge und Landungen, Gangwechsel, Nitro
- **Trigger**: Widerstand bei Gas und Bremse, ein Ruck bei harten Stößen, leichtes Gaspedal in der Luft, Rattern bei durchdrehenden oder blockierenden Rädern

Das Spiel wird nur gelesen, nie verändert.

## Was du brauchst

- Linux mit **PCSX2** 2.x (normal installiert, Flatpak ist nicht getestet)
- Einen PS5-Controller (**DualSense**), verbunden **über Bluetooth**. Per Kabel ist es nicht getestet, und das Programm sucht den Controller bisher nur über Bluetooth
- **Dein eigenes** Need for Speed Underground, **europäische Version SLES-51967**, als `.iso`-Datei, und das BIOS deiner eigenen PS2. Andere Versionen gehen nicht, weil die Daten dort an anderer Stelle im Speicher liegen

Spieldateien sind hier keine dabei. Bitte auch nicht danach fragen.

## Installieren

1. PCSX2 einmal starten, deinen Controller dort einrichten und PCSX2 wieder schließen.
2. Ein Terminal öffnen und diese drei Zeilen eingeben, in der letzten mit dem Weg zu deiner Spieldatei:

```sh
git clone https://github.com/enjoadameidon/underground-haptics.git
cd underground-haptics
./install.sh "/weg/zu/Need for Speed Underground.iso"
```

Das Installationsskript
1. installiert fehlende Programme (es zeigt den Befehl und fragt vorher),
2. baut das kleine Programm für den Controller,
3. gibt dir bei Bedarf Zugriff auf den Controller (fragt vorher),
4. stellt PCSX2 ein: schaltet PINE an und legt nur für dieses eine Spiel ein Controller-Profil an, in dem die eigene Vibration des Emulators aus ist. Deine Tastenbelegung bleibt, geänderte Dateien werden als `*.before-haptics` gesichert,
5. holt die Aufprallgeräusche aus deiner eigenen Spieldatei. Sie bleiben auf deinem Computer.

## Spielen

1. Controller über Bluetooth verbinden
2. Im Terminal `underground-haptics` eingeben
3. Spiel starten und losfahren

Wenn du PCSX2 schließt, beendet es sich von selbst.

## Einstellen

In der Datei `~/.config/underground-haptics.json`:

| Name | Bedeutung | Bereich | Normal |
|---|---|---|---|
| `vibration` | Stärke der Vibration | 0–10 | 5 |
| `sound_objects` | Ton bei Schildern, Hütchen, Zäunen (0 = aus) | 0–10 | 8 |
| `sound_crashes` | Ton bei Zusammenstößen mit Autos und Wänden (0 = aus) | 0–10 | 0 |
| `trigger_kick` | Ruck in den Triggern bei harten Stößen | 0–8 | 3 |
| `gas_strength`, `brake_strength` | Widerstand von Gas und Bremse | 1–8 | 4, 6 |
| `gas_start`, `brake_start` | ab wo der Widerstand beginnt | 0–9 | 2, 3 |

Die beiden Lautstärken wirken sofort, alles andere nach einem Neustart von `underground-haptics`.

## Wenn etwas nicht geht

| Problem | Lösung |
|---|---|
| „No DualSense found“ | Kabel abziehen, über Bluetooth verbinden |
| Es passiert gar nichts | Ist es die europäische Version? Ist PINE in den erweiterten Einstellungen von PCSX2 an (Slot 28011)? |
| Vibration fühlt sich plump an | PCSX2 vibriert noch selbst. PCSX2 schließen, dann `python3 src/setup_pcsx2.py` |
| Kein Zugriff auf den Controller | `./install.sh` mit verbundenem Controller nochmal starten, bei Schritt 3 mit `j` antworten, Controller aus- und einschalten |
| Kein Ton | `python3 src/setup_sounds.py spiel.iso` |
| Keine Trigger-Effekte | [dualsensectl](https://github.com/nowrep/dualsensectl) fehlt |

Nur ein Programm gleichzeitig kann aus PCSX2 lesen. Schließe also andere Programme, die PINE benutzen.

## Entfernen

PCSX2 schließen, dann `~/.local/share/underground-haptics/app/uninstall.sh` starten. Spiel und Spielstände bleiben.

## Unterstützen

Der Mod ist kostenlos. Wenn er dir Spaß macht, kannst du mich auf [Patreon](https://www.patreon.com/EnjoAdamEidon) unterstützen.

## Stand

Gebaut und getestet auf **einem** Computer (Linux Mint, ein DualSense). Dort läuft es sehr gut. Rückmeldungen von anderen sind unter „Issues“ willkommen. Die Kommentare im Programm sind auf Deutsch.

## Lizenz und Danksagung

Programm: [Mozilla Public License 2.0](LICENSE). Es baut auf der Arbeit anderer auf, siehe [CREDITS.md](CREDITS.md).

Dies ist ein inoffizielles Fan-Projekt, ohne Verbindung zu Electronic Arts, Sony oder dem PCSX2-Team und nicht von ihnen unterstützt. „Need for Speed“, „PlayStation“ und „DualSense“ sind Marken ihrer Eigentümer. Nutzung auf eigene Gefahr.
