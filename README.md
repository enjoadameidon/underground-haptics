# Underground Haptics

**Feel Need for Speed Underground (PS2) in your DualSense.** Real driving data from the running game becomes detailed vibration, trigger effects and sound from the controller's speaker.

🇩🇪 [Deutsche Anleitung](README.de.md)

The idea: **the controller is the car body.** Scrape a wall on the left and the left grip scrapes. Knock over a sign and it clatters in your hands.

## What it does

- **Impacts** where they happen: left, right, front or rear, light tap to full crash
- **Knock-over objects**: signs, fences, cones and barrels play the game's original sound through the controller, louder with speed. The dull part of the sound goes into the grips, stronger for heavier objects
- **Driving**: kerbs, gravel, sliding, wall scraping, jumps and landings, gear changes, nitrous
- **Triggers**: resistance on gas and brake, a kick on hard hits, a light gas pedal in the air, rattling when wheels spin or lock

The game is only read, never modified.

## What you need

- Linux with a native **PCSX2** 2.x (Flatpak is untested)
- A PS5 **DualSense connected over Bluetooth**. A cable connection is untested, and so far the program only looks for the controller over Bluetooth
- **Your own copy** of Need for Speed Underground, **PAL version SLES-51967**, as an `.iso` file, and your own PS2 BIOS. Other versions do not work, because the data sits elsewhere in memory

No game files are included here, and please do not ask for any.

## Installation

Start PCSX2 once, set up your controller there, and close it again. Then:

```sh
git clone https://github.com/enjoadameidon/underground-haptics.git
cd underground-haptics
./install.sh "/path/to/Need for Speed Underground.iso"
```

The installer
1. installs missing programs (it shows the command and asks first),
2. builds the small controller program,
3. gives you access to the controller if needed (asks first),
4. sets up PCSX2: switches on PINE and creates a controller profile for this one game, with the emulator's own rumble turned off. Your button mapping is kept, changed files are backed up as `*.before-haptics`,
5. takes the impact sounds from your own disc image. They stay on your computer.

## Playing

1. Connect the DualSense over Bluetooth
2. Run `underground-haptics` in a terminal
3. Start the game and drive

It stops by itself when you close PCSX2.

## Settings

Edit `~/.config/underground-haptics.json`:

| Setting | Meaning | Range | Default |
|---|---|---|---|
| `vibration` | overall vibration strength | 0–10 | 5 |
| `sound_objects` | speaker volume for signs, cones, fences (0 = off) | 0–10 | 8 |
| `sound_crashes` | speaker volume for crashes into cars and walls (0 = off) | 0–10 | 0 |
| `trigger_kick` | trigger kick on hard hits | 0–8 | 3 |
| `gas_strength`, `brake_strength` | trigger resistance | 1–8 | 4, 6 |
| `gas_start`, `brake_start` | where the resistance begins | 0–9 | 2, 3 |

The two volumes change immediately, everything else after a restart of `underground-haptics`.

## If something does not work

| Problem | Solution |
|---|---|
| "No DualSense found" | Unplug the cable and connect over Bluetooth |
| Nothing at all | Is PINE on in the PCSX2 advanced settings, with slot 28011? Is it the PAL version? |
| Vibration feels flat and crude | PCSX2 is still rumbling itself. Close it and run `python3 src/setup_pcsx2.py` |
| Permission denied | Run `./install.sh` again with the controller connected, accept step 3, then switch the controller off and on |
| No sound | Run `python3 src/setup_sounds.py game.iso` |
| No trigger effects | [dualsensectl](https://github.com/nowrep/dualsensectl) is missing |

Only one program at a time can read from PCSX2, so close other tools that use PINE.

## Uninstall

Close PCSX2, then run `~/.local/share/underground-haptics/app/uninstall.sh`. Your game and saves are not touched.

## Support

This mod is free. If you enjoy it, you can support me on [Patreon](https://www.patreon.com/EnjoAdamEidon).

## State of things

Built and tested on **one** computer (Linux Mint, one DualSense). It works very well there. Reports from other setups are welcome in the issues. The comments in the code are in German.

Made by enjoadameidon together with Claude (Anthropic).

## License and credits

Code: [Mozilla Public License 2.0](LICENSE). It builds on the work of others, see [CREDITS.md](CREDITS.md).

This is an unofficial fan project, not affiliated with or endorsed by Electronic Arts, Sony or the PCSX2 team. "Need for Speed", "PlayStation" and "DualSense" are trademarks of their owners. Use at your own risk.
