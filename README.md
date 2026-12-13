# Christmas tree lights (xmas_lights branch)

This branch drives a 50-LED WS2811 string on a Christmas tree from a Raspberry Pi, with a web page for control and a sunset-to-bedtime schedule. It started as a copy of Pi Rainbow (see History at the end) and was rewritten in December 2026.

## Where it runs

| Item | Value |
|------|-------|
| Pi | Raspberry Pi Zero W (ARMv6, needs the 32-bit OS) |
| OS | Raspberry Pi OS 13 (Trixie) Lite, 32-bit |
| Hostname | `xmas` |
| Address | `pi@192.168.1.92` (SSH, key or password), DHCP from the router |
| Code | `/home/pi/Python/pi_tree` (clone of this branch) |
| Python libraries | venv at `/home/pi/lights-venv` (Flask, rpi_ws281x) |
| Web interface | `http://192.168.1.92` (port 80) |
| LEDs | 50 x WS2811, RGB order, data on GPIO18. LED 0 is at the bottom, LED 49 is the star |
| Service | `xmas-lights.service` (systemd, runs as root, starts at boot) |

## Web interface

* Power button. Turning off fades the tree out; turning on fades it in.
* Live preview of the tree, updated four times a second.
* Pattern tiles. Shuffle changes pattern every few minutes. Next skips to another pattern.
* Brightness and speed sliders, colour picker for Solid Colour, and star style (Gold, Twinkle, White, Off).
* Schedule: lights on at sunset (with an offset in minutes) or at a fixed time, off at a fixed time; or Always on.
* Settings: minutes between shuffle changes, and the latitude and longitude used for sunset.

Settings are saved to `state.json` in the code directory two seconds after the last change, and are restored at startup.

## Patterns

| Pattern | Description |
|---------|-------------|
| Twinkle | Warm white with random sparkles |
| Candy Cane | Red and white stripes moving up the tree |
| Traditional | Red, green, gold and blue bulbs taking turns to glow |
| Snowfall | Snowflakes drifting down the tree |
| Comet | Coloured comets with fading tails shooting up the tree |
| Rainbow | A smooth rainbow flowing up the tree |
| Breathe | The whole tree slowly fades between festive colours |
| Candlelight | Gentle warm flicker |
| Fireplace | Flames rising from the bottom of the tree |
| Fill Up | Lights drop and stack up until the tree is full |
| Confetti | Random coloured flashes that fade away |
| Rainbow Bands | The original NHS rainbow sequences in bands |
| Knight Rider | A red light sweeping up and down |
| Solid Colour | The whole tree in one chosen colour |
| Star Only | Only the star is lit |

Shuffle uses every pattern except Solid Colour and Star Only.

## Schedule

The schedule only changes the power when the scheduled state changes. If the lights are turned on by hand at 14:00, they stay on; the schedule turns them off at the off time. If they are turned off by hand during the evening, they stay off until the next on time.

With **Always on** the lights are switched on when the option is chosen and whenever the service starts (including after a reboot or power cut), and there is no off time. The power button still turns them off; they then stay off until turned back on or the service restarts.

Sunset is calculated on the Pi (NOAA sunrise equation), so no internet access is needed apart from the clock. The default location is London. If the off time is earlier than the on time, the off time is taken as the next day.

## Commands

| Task | Command |
|------|---------|
| Check status | `sudo systemctl status xmas-lights` |
| Stop the lights | `sudo systemctl stop xmas-lights` |
| Start the lights | `sudo systemctl start xmas-lights` |
| Restart after editing the code | `sudo systemctl restart xmas-lights` |
| Stop starting at boot (end of season) | `sudo systemctl disable --now xmas-lights` |
| Start at boot again (next season) | `sudo systemctl enable --now xmas-lights` |
| Show the log | `sudo journalctl -u xmas-lights` |
| Follow the log | `sudo journalctl -u xmas-lights -f` |
| Run by hand for debugging | `sudo systemctl stop xmas-lights`, then `cd ~/Python/pi_tree && sudo ~/lights-venv/bin/python lights.py` |
| Read the state from another machine | `curl http://192.168.1.92/api/state` |

Only one copy can run at a time, because each copy needs port 80 and GPIO18. Stop the service before running the program by hand.

## Each season

1. Connect the LED power supply and the Pi, and power both on.
2. Wait about a minute for the Pi to boot. The service starts and the schedule decides whether the lights are on.
3. Open `http://192.168.1.92`. If the page loads but the tree is dark, press the power button and check the preview shows lights.
4. If the preview shows lights and the tree is dark, the fault is in the wiring. Check the list below.
5. If the page does not load, check the service with `sudo systemctl status xmas-lights`.

To check the colour order, select Solid Colour, pick pure red and set the star to White. If the tree shows green instead of red, change `WS2811_STRIP_RGB` to `WS2811_STRIP_GRB` in `driver.py` and restart.

## Wiring checklist

* Data wire on GPIO18, which is physical pin 12.
* The Pi's GND is connected to the LED power supply's ground. Without a common ground the string stays dark or shows random colours.
* The Pi is connected to the input end of the string, marked DIN or with an arrow pointing away from the Pi.
* The string has its own power supply at the string's voltage. Do not power it from the Pi.
* If only the first few LEDs work or the colours are wrong from one point onwards, the pixel at that point has probably failed.
* Keep the data and ground wires from the Pi short, twisted together, and connected at the string's input plug. In December 2026 the string showed brief white flashes in moving patterns (not in Solid Colour). The old `rainbow.py` flashed the same way in its fast Cycle mode, so the cause was the signal, not the code. Halving the wire length and twisting the pair stopped it. The Pi's 3.3 V data signal is marginal for WS2811 LEDs; if the flashes return, fit a 74AHCT125 level shifter (powered from 5 V, input from GPIO18, output to DIN, pin 1 to ground). Do not use the BSS138 bidirectional level converter boards, which are too slow for this signal.
* On-board audio must be off (`dtparam=audio=off` in `/boot/firmware/config.txt`), because it uses the same PWM hardware as GPIO18. `install.sh` sets this.

## Code layout

| File | Purpose |
|------|---------|
| `lights.py` | Entry point. Flask web server and JSON API, starts the engine and scheduler |
| `engine.py` | Frame loop at 40 fps: crossfades, power fade, shuffle, gamma correction, brightness, star |
| `patterns.py` | The patterns and the star styles |
| `schedule.py` | Sunset calculation and the scheduler thread |
| `state.py` | Settings, validation and saving to `state.json` |
| `driver.py` | LED output through rpi_ws281x, or a simulated driver |
| `config.py` | Pin, LED count, star position, frame rate, port |
| `templates/index.html`, `static/` | Web page |
| `tests.py` | Unit tests and a per-pattern benchmark |
| `install.sh` | Installs libraries and the service |
| `xmas-lights.service` | systemd unit template used by `install.sh` |

### API

| Request | Purpose |
|---------|---------|
| `GET /api/state` | Settings, schedule times, current pattern, frame rate, pattern list |
| `POST /api/state` | Change settings. JSON body with only the keys to change, for example `{"pattern": "fire", "brightness": 40}`. Bad values return 400 with an error message and nothing is changed |
| `POST /api/next` | Skip to another pattern |
| `GET /api/frame` | Current LED colours as hex, for the preview |

### Adding a pattern

Write a subclass of `Pattern` in `patterns.py` with `id`, `name` and `description`, and a `render(dt, opts)` method that returns one `(r, g, b)` tuple per LED below the star (values 0 to 255, position 0 at the bottom). `dt` is the time since the last frame in seconds, already scaled by the speed setting. Add the class to `PATTERNS` at the end of the file. It then appears on the web page and in Shuffle. Add a gradient for its tile to `SWATCH` in `static/app.js`, otherwise the tile has a plain background.

Each frame must take well under 25 ms on the Pi Zero. `python tests.py bench` prints the time per frame for each pattern; in December 2026 the slowest (Fireplace) took 3.2 ms.

## Installing on a new SD card

1. In Raspberry Pi Imager choose device Raspberry Pi Zero (not Zero 2 W) and Raspberry Pi OS Lite (32-bit). In the settings set hostname `xmas`, user `pi`, the Wi-Fi network, and enable SSH with the PC's public key.
2. Boot the Pi and log in with SSH.
3. Restore `~/.ssh/github_pi_rainbow` and `~/.ssh/config` from a backup, or create a new deploy key (see GitHub access below).
4. Clone the code and install:

```
sudo apt update && sudo apt full-upgrade -y
sudo apt install -y git
mkdir -p ~/Python && cd ~/Python
git clone -b xmas_lights git@github.com:plumpmonkey/pi_rainbow.git pi_tree
cd pi_tree
sudo ./install.sh
sudo reboot
```

`install.sh` installs `python3-venv`, `python3-dev` and `build-essential`, creates the venv at `~/lights-venv`, installs `requirements.txt` into it (piwheels supplies prebuilt ARMv6 wheels), turns off on-board audio, and installs, enables and starts the service. It can be run again at any time; it does not recreate an existing venv.

## Updating the code

`~/Python/pi_tree` on the Pi is a clone on the `xmas_lights` branch and can pull from and push to this repository.

To edit on the Pi:

```
cd ~/Python/pi_tree
git pull
emacs patterns.py
sudo systemctl restart xmas-lights
git commit -am "Describe the change"
git push
```

To edit elsewhere, push to `xmas_lights`, then on the Pi run `git pull` and `sudo systemctl restart xmas-lights`. Run `sudo ./install.sh` instead of the restart if `requirements.txt` or `xmas-lights.service` changed.

## Testing without the Pi

The code runs on any machine with Python 3 and Flask. Without rpi_ws281x, or with `LIGHTS_SIMULATE=1`, it uses a simulated driver and the web page preview shows what the tree would do.

```
python -m venv venv
venv/bin/pip install flask
LIGHTS_SIMULATE=1 LIGHTS_PORT=8080 LIGHTS_STATE=/tmp/state.json venv/bin/python lights.py
```

Then open `http://localhost:8080`. On Windows use `venv\Scripts\python` and set the variables with `$env:LIGHTS_SIMULATE="1"` and so on.

`python tests.py` runs the unit tests (patterns stay in range at all speeds, settings validation and saving, sunset times for London, schedule windows past midnight, the engine end to end). They take a few seconds on a PC and about four minutes on the Pi Zero.

## GitHub access from the Pi

The Pi authenticates with a deploy key, `~/.ssh/github_pi_rainbow` (ed25519). It is registered under this repository's Settings > Deploy keys as "pi@zerow-3 (xmas lights Pi)" with write access. A deploy key gives access to this repository only. `~/.ssh/config` on the Pi selects the key for `github.com`:

```
Host github.com
    IdentityFile ~/.ssh/github_pi_rainbow
    IdentitiesOnly yes
```

If the key is lost, generate a new one and add it as a deploy key with write access:

```
ssh-keygen -t ed25519 -N "" -C "pi@xmas pi_rainbow deploy" -f ~/.ssh/github_pi_rainbow
printf "Host github.com\n    IdentityFile ~/.ssh/github_pi_rainbow\n    IdentitiesOnly yes\n" >> ~/.ssh/config
cat ~/.ssh/github_pi_rainbow.pub
```

Delete the old deploy key from the repository settings when it is replaced. GitHub does not accept RSA keys shorter than 3072 bits, so the Pi's old 2048-bit `~/.ssh/id_rsa` cannot be used.

## Network

The Pi gets its address from the router by DHCP (NetworkManager connection `netplan-wlan0-Monkeynet`). The router gives it 192.168.1.92 with gateway 192.168.1.254. To guarantee the address, add a DHCP reservation on the router for the Pi's MAC address, `b8:27:eb:0e:1f:e2`.

The old Stretch install used a static address in `/etc/dhcpcd.conf` with the gateway set to the previous router's address, 192.168.1.1. The Pi could reach the LAN but not the internet. Using DHCP avoids this when the router changes.

## History

The original Pi Rainbow (`master` branch) was an NHS and key worker tribute from the 2020 lockdown: a Flask page and ten rainbow patterns in `rainbow.py`, run by hand in `screen`. The first Christmas version added a gold star on the last LED and was still started by hand each year, so after a reboot nothing ran and the web interface appeared broken.

In December 2026 the Pi was rebuilt on Trixie and the code was rewritten: a frame-based engine with crossfades and gamma correction, fifteen patterns, a new web page, settings saved across restarts, a schedule, and a systemd service. The original rainbow sequences are kept as the Rainbow Bands pattern.

Original kit list:

* [Raspberry Pi](https://www.raspberrypi.org/)
* [Power Supply](https://www.amazon.co.uk/gp/product/B07DQKM9P7)
* [WS2811 LED string lights](https://www.amazon.co.uk/gp/product/B01AU6UG70)
