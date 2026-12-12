# Christmas tree lights (xmas_lights branch)

This branch is the Christmas tree version of Pi Rainbow. The original NHS rainbow documentation follows this section.

## Where it runs

| Item | Value |
|------|-------|
| Pi | Pi Zero W, hostname `zerow-3`, Raspbian 9 (Stretch) |
| Address | `pi@192.168.1.92` (SSH) |
| Code | `/home/pi/Python/pi_tree` (a copy of `pi_rainbow` with the tree changes) |
| Web interface | `http://192.168.1.92` (port 80) |
| LEDs | 50 x WS2811, data on GPIO18 |
| Service | `xmas-lights.service` (systemd, starts at boot) |

## Changes from master

* The last LED after the violet section (`GOLD_TOP`) is the star at the top of the tree. It stays lit gold in every mode, including Off.
* `NUM_VIOLET` reduced from 4 to 3 to make room for the star.
* Knight Rider mode is red instead of green.
* `random_segment()` and `quick_flash_white()` are removed from the random pattern list.
* `thursdayClap()` updates all LEDs at once per loop instead of one at a time.
* Flask debug mode is off. With debug on, the reloader starts the program twice and both copies try to drive the LEDs.
* `all_green()` (pattern 10) exists but is never selected, because patterns are picked with `random.randint(0,9)`.

## Start on boot

Before December 2026 the program was started by hand each year with `sudo python3 ./rainbow.py` inside `screen`. After a reboot nothing ran, so the web interface appeared broken.

It now runs as a systemd service. The unit file is `xmas-lights.service` in this repository and is installed at `/etc/systemd/system/xmas-lights.service`.

The program has two behaviours that the service works around:

* The LED thread starts only when the first web request arrives.
* The initial mode is `UNKNOWN`, which lights nothing.

The service's `ExecStartPost` line sends `control=rainbow` to `http://localhost/` once the web server is up, so the lights start in Rainbow mode without anyone opening the page.

To install the service on a fresh SD card:

```
cd ~/Python/pi_tree
sudo install -m 644 xmas-lights.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now xmas-lights
```

## Commands

| Task | Command |
|------|---------|
| Check status | `sudo systemctl status xmas-lights` |
| Stop the lights | `sudo systemctl stop xmas-lights` |
| Start the lights | `sudo systemctl start xmas-lights` |
| Restart after editing `rainbow.py` | `sudo systemctl restart xmas-lights` |
| Stop starting at boot (end of season) | `sudo systemctl disable --now xmas-lights` |
| Start at boot again (next season) | `sudo systemctl enable --now xmas-lights` |
| Show the log | `sudo journalctl -u xmas-lights` |
| Follow the log | `sudo journalctl -u xmas-lights -f` |
| Run by hand for debugging | `sudo systemctl stop xmas-lights`, then `cd ~/Python/pi_tree && sudo python3 ./rainbow.py` |

Only one copy can run at a time, because each copy needs port 80 and GPIO18. Stop the service before running the program by hand.

Modes are changed from the web interface: Rainbow, Cycle Lights, Knight Rider, Clap and Off.

## Each season

1. Connect the LED power supply and the Pi, and power both on.
2. Wait about a minute for the Pi to boot. The lights start in Rainbow mode.
3. If the lights stay dark, check that the service is running with `sudo systemctl status xmas-lights`.
4. If the service is running and the lights are still dark, the fault is in the wiring. Check the list below.

## Wiring checklist

* Data wire on GPIO18, which is physical pin 12.
* The Pi's GND is connected to the LED power supply's ground. Without a common ground the string stays dark or shows random colours.
* The Pi is connected to the input end of the string, marked DIN or with an arrow pointing away from the Pi.
* The string has its own power supply at the string's voltage. Do not power it from the Pi.
* If only the first few LEDs work or the colours are wrong from one point onwards, the pixel at that point has probably failed.

## Updating the code

`~/Python/pi_tree` on the Pi is a clone on the `xmas_lights` branch and can pull from and push to this repository.

To edit on the Pi:

```
cd ~/Python/pi_tree
git pull
emacs rainbow.py
sudo systemctl restart xmas-lights
git commit -am "Describe the change"
git push
```

To edit elsewhere, push to `xmas_lights`, then on the Pi run `git pull` and `sudo systemctl restart xmas-lights`.

### GitHub access from the Pi

The Pi authenticates with a deploy key, `~/.ssh/github_pi_rainbow` (ed25519). It is registered under this repository's Settings > Deploy keys as "pi@zerow-3 (xmas lights Pi)" with write access. A deploy key gives access to this repository only. `~/.ssh/config` on the Pi selects the key for `github.com`.

The Pi's older `~/.ssh/id_rsa` is 2048-bit RSA. GitHub no longer accepts new RSA keys shorter than 3072 bits, so it cannot be used.

If the SD card is rebuilt, generate a new key and add it as a deploy key with write access:

```
ssh-keygen -t ed25519 -N "" -C "pi@zerow-3 pi_rainbow deploy" -f ~/.ssh/github_pi_rainbow
printf "Host github.com\n    IdentityFile ~/.ssh/github_pi_rainbow\n    IdentitiesOnly yes\n" >> ~/.ssh/config
cat ~/.ssh/github_pi_rainbow.pub
```

Delete the old deploy key from the repository settings when it is replaced.

## Network

The Pi's wlan0 address is static, set in `/etc/dhcpcd.conf`:

```
interface wlan0
static ip_address=192.168.1.92
static routers=192.168.1.254
static domain_name_server=192.168.1.254 8.8.8.8
```

Until December 2026 the gateway and DNS server were set to `192.168.1.1`, the old router's address. The Pi could reach the LAN but not the internet, so `git pull` failed with "No route to host". If the router changes again, update both lines and reboot.

---

# Pi Rainbow
A Raspberry Pi Powered NHS Rainbow using WS2811 a neopixels string.

Inspired by a similar project, I decided to implement my own tribute to the NHS and Keyworkers during the COVID-19 lockdown. A Flask-based web interface gives basic control over the lights. 10 different light patterns have been impletemented and a pattern is randomly selected and played.

The code is setup for a default 50 LED string, but is easily changed by changing the #defines at the top of `rainbow.py`

# Kit

* [Raspberry Pi](https://www.raspberrypi.org/)
* [Power Supply](https://www.amazon.co.uk/gp/product/B07DQKM9P7)
* [WS2811 LED string lights](https://www.amazon.co.uk/gp/product/B01AU6UG70)

# Wiring

I suggest watching the following youtube video on how to connect the lights to power supply and Pi - [How to wire up WS2811 RGB LEDs to the Raspberry Pi](https://www.youtube.com/watch?v=KJupt2LIjp4&feature=youtu.be)

GPIO Pin 18 is used for the data signal. If you wish to modify this, change this at the top of `rainbow.py`

# Prerequisites
Download the project code using `git clone`

Install the WS2811 and Flask prerequisites using the following command:
```
    $ sudo pip3 install -r requirements.txt
```

# How to run
Run the program using the following command: (The ws2811 library needs root access so we must use sudo)
```
   $ sudo python3 rainbow.py
```

As this python program needs to be running, I suggest using something like `screen` or `byobu` to have a detachable terminal session so that you can close out out SSH session and leave the program running.

Navigate to the web interface at `<ip address>`. The flask server runs on port 80, so if you have another webserver running on this Pi, you will need to change the Flask config to use a different port.

There are 4 modes 
  * Rainbow - The main keyworker tribute
  * Cycle Lights - A basic colour cycling mode
  * Knight Rider - Well... you just have to, dont you.
  * Lights Off
 
![IMG_20200410_183300](https://user-images.githubusercontent.com/6984867/79011094-32a2ec80-7b5b-11ea-9383-a6c46272a75e.jpg)
