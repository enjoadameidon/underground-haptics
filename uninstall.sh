#!/bin/sh
# Removes everything the installer created. Your game, saves and PCSX2 stay.
D=${XDG_DATA_HOME:-$HOME/.local/share}/underground-haptics
if [ -f "$D/app/src/setup_pcsx2.py" ]; then
    python3 -B "$D/app/src/setup_pcsx2.py" undo || exit 1
fi
rm -rf "$D" "$HOME/.local/bin/underground-haptics" "${XDG_CONFIG_HOME:-$HOME/.config}/underground-haptics.json"
echo "Underground Haptics removed."
[ -e /etc/udev/rules.d/70-dualsense.rules ] && echo "The controller rule stays. To remove it: sudo rm /etc/udev/rules.d/70-dualsense.rules"
exit 0
