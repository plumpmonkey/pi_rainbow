#!/bin/sh
# Install or update the Christmas lights service.
# Run from the repository on the Pi:  sudo ./install.sh
# Safe to run again after a git pull.
set -eu

if [ "$(id -u)" -ne 0 ]; then
    echo "Run this with sudo: sudo ./install.sh" >&2
    exit 1
fi

DIR=$(cd "$(dirname "$0")" && pwd)
OWNER=${SUDO_USER:-pi}
HOME_DIR=$(getent passwd "$OWNER" | cut -d: -f6)
VENV="$HOME_DIR/lights-venv"
REBOOT=no

echo "== Libraries ($VENV)"
if [ ! -x "$VENV/bin/python" ]; then
    apt-get update
    apt-get install -y python3-venv python3-dev build-essential
    sudo -u "$OWNER" python3 -m venv "$VENV"
fi
sudo -u "$OWNER" "$VENV/bin/pip" install --quiet --upgrade -r "$DIR/requirements.txt"
"$VENV/bin/python" -c "import flask, rpi_ws281x"

echo "== On-board audio (shares PWM with GPIO18)"
CONFIG=/boot/firmware/config.txt
[ -f "$CONFIG" ] || CONFIG=/boot/config.txt
if grep -q '^dtparam=audio=on' "$CONFIG"; then
    sed -i 's/^dtparam=audio=on/dtparam=audio=off/' "$CONFIG"
    REBOOT=yes
    echo "Audio turned off in $CONFIG"
else
    echo "Audio already off"
fi

echo "== Service"
sed -e "s|@DIR@|$DIR|g" -e "s|@VENV@|$VENV|g" "$DIR/xmas-lights.service" \
    > /etc/systemd/system/xmas-lights.service
systemctl daemon-reload
systemctl enable xmas-lights
systemctl restart xmas-lights
sleep 5
systemctl --no-pager --lines=5 status xmas-lights || true

echo
echo "Web interface: http://$(hostname -I | awk '{print $1}')/"
if [ "$REBOOT" = yes ]; then
    echo "Reboot needed for the audio change: sudo reboot"
fi
