#!/bin/sh
# Underground Haptics installer.  Usage: ./install.sh "/path/to/Need for Speed Underground.iso"
set -e
cd "$(dirname "$(readlink -f "$0")")"
ISO=$1
[ "$(id -u)" = 0 ] && { echo "Please run this as your normal user, not with sudo."; exit 1; }
[ -n "$ISO" ] && [ ! -f "$ISO" ] && { echo "File not found: $ISO"; exit 1; }
DATA=${XDG_DATA_HOME:-$HOME/.local/share}; APP=$DATA/underground-haptics/app; BIN=$HOME/.local/bin
ask() { printf '%s [y/N] ' "$1"; read -r a || a=n; case $a in y|Y|yes|j|J|ja) return 0;; *) return 1;; esac; }
missing() {
    M=
    command -v cc >/dev/null && command -v make >/dev/null || M="$M compiler"
    command -v python3 >/dev/null || M="$M python3"
    python3 -c 'import numpy' 2>/dev/null || M="$M numpy"
    python3 -c 'import ctypes; ctypes.CDLL("libopus.so.0")' 2>/dev/null || M="$M opus"
    command -v dualsensectl >/dev/null || M="$M dualsensectl"
}
echo "1/5  Checking required programs"
missing
if [ -n "$M" ]; then
    echo "     Missing:$M"
    if command -v apt-get >/dev/null; then C="sudo apt-get install -y build-essential python3-numpy libopus0 dualsensectl"
    elif command -v dnf >/dev/null; then C="sudo dnf install -y gcc make python3-numpy opus"
    elif command -v pacman >/dev/null; then C="sudo pacman -S --needed base-devel python-numpy opus"
    else C=; fi
    if [ -n "$C" ] && ask "     Install with: $C ?"; then $C || true; fi
    missing
    case "$M" in
        "") ;;
        " dualsensectl") echo "     dualsensectl is still missing: everything works except the trigger effects. See https://github.com/nowrep/dualsensectl";;
        *) echo "     Still missing:$M. Please install and run this again."; exit 1;;
    esac
fi
echo "2/5  Building and copying to $APP"
make -s
mkdir -p "$APP" "$BIN"
cp -r build src sounds config LICENSE CREDITS.md README.md uninstall.sh "$APP/"
rm -rf "$APP/src/__pycache__"
printf '#!/bin/sh\nexec python3 "%s/src/effekte.py" live\n' "$APP" > "$BIN/underground-haptics"
chmod +x "$BIN/underground-haptics"
echo "3/5  Controller access"
H=$(python3 -B -c 'import sys; sys.path.insert(0, "src"); import haptik; print(haptik.funk())')
if [ -n "$H" ] && [ -w "$H" ]; then echo "     OK ($H)"
elif [ -n "$H" ] || [ ! -e /etc/udev/rules.d/70-dualsense.rules ]; then
    [ -z "$H" ] && echo "     No DualSense connected over Bluetooth right now."
    if ask "     Install a rule so you may use the controller without root (needs sudo)?"; then
        sudo cp config/70-dualsense.rules /etc/udev/rules.d/ && sudo udevadm control --reload && echo "     Done. Switch the controller off and on once."
    fi
fi
echo "4/5  Setting up PCSX2"
python3 -B src/setup_pcsx2.py || { echo "     Later: python3 \"$APP/src/setup_pcsx2.py\""; }
echo "5/5  Sounds from your own disc"
if [ -n "$ISO" ]; then python3 -B src/setup_sounds.py "$ISO"
else echo "     Skipped. Without it there is vibration but no sound. Later: python3 \"$APP/src/setup_sounds.py\" game.iso"; fi
echo; echo "Ready. Connect the DualSense over Bluetooth, start the game and run:  underground-haptics"
case ":$PATH:" in *":$BIN:"*) ;; *) echo "($BIN is not in your PATH yet: log in again, or run $BIN/underground-haptics)";; esac
