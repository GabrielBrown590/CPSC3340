# Heartbeat Twin
## Overview
A piece of art where you find your "heartbeat twin" the person with the heartbeat most similar to yours.

For each person: records their heartbeat, visualizes the previous users heartbeat, the most different heartbeat and the most similar heartbeat while also tactilizing them, displays and prints a heartbeat diagram of the user and the heartbeat twin, and logs the user for later matching.

## Hardware
Parts: Raspberry pi, ESP32, pulse sensor, thermal printer, monitor, wooden box, 2 vibration motors

Wiring:
| Part | Pin | ESP32 |
|---|---|---|
| Pulse sensor signal | S | GPIO 15 |
| Pulse sensor power | + / − | 3.3 V / GND |
| Motor module 1 | IN | GPIO 18 |
| Motor module 2 | IN | GPIO 17 |
| Motor modules power | VCC / GND | 5 V / GND |

ESP32 connects to Raspberry Pi over usb cable for serial communication. Printer connects to Raspberry Pi over usb b to a cable.

## Repo layout

| file/folder | explanation|
|---|---|
|picode.py | main file containing all python code, handles visualization and most logic and orchestrates communication |
|esp32_code.ino | code flashed onto the ESP32. Handles the heartrate reading and reporting and activates the vibration motors when it recieves the signal from the pi.|
|fonts| Contains 2 fonts (.ttf files) used by pycode.py: EBGaramond-Regular.ttf and IBMPlexMono-Regular.ttf|
|heartRatelog.jsonl| Contains all logged heartbeats(bpm used to match to future people and ibi used to draw a heartbeat diagram), each identified by an id that is never revealed to the user, encouraging more exploration.

## setup
### ESP32
Install pulsesensor playground which is the library used to handle the pulse data, upload the sketch.

### Raspberry pi
install neccessarry python libraries
```bash
pip install pyserial pygame pillow python-escpos pyusb --break-system-packages
```

## Running
1. First set testing mode to the desired value in the picode, true allows you to generate a fake heartbeat with the spacebar and skip stages with the arrowkeys.

2. Next stop the desktop so no cursor is drawn
   ```bash
   sudo systemctl stop lightdm
   ```

3. Start a tmux session so the program keeps running even if ssh closes
    ```bash
    tmux
    ```
4. Run the program straight to the screen without going through the desktop
    ```bash
    sudo SDL_VIDEODRIVER=kmsdrm PYTHONPATH=/home/stu3340/.local/lib/python3.13/site-packages python3 picode.py
    ```
    - `SDL_VIDEODRIVER=kmsdrm` makes pygame draw directly to the monitor without the desktop.
   - `sudo` gives access to the screen, the serial port and the USB printer.
   - `PYTHONPATH` points root's Python at the packages installed for the normal user. If yours are elsewhere, check the **Location:** line of `python3 -m pip show python-escpos`.


## How it works
### ESP32 vs Pi
Because this project uses pygame, I wanted to do as much stuff on the Pi as possible. And so, the only things handled by the ESP32 are the reading of the user’s heartbeat(handled via PulseSensorPlayground) and the motors that produce the tactile feeling of the heartbeat.

The ESP32 sends a signal whenever it detects a beat with the bpm and IBI(inter beat intervals, essentially just the time between this beat and the last). The ESP32 also sends a signal if there has been no beat detected for a while, meaning the user stepped away. If the beat disappears in stage 1 then the program reverts back to stage 0. 

The only signal sent from the Pi to the esp32 is a thump signal, sent every time a heartbeat being visualized is at it’s peak. This is done so that the pi is the only source coordinating the thumps and the visualized heartbeats, thus making sure they line up.

### stages
|stage | what happens|
|---|---|
|0|Messages show, enticing user to interact|
|1|Text is shown, introducing the study this is based on|
|2|Previous heartbeat is shown and felt|
|3|Most different heartbeat is shown and felt|
|4|Message saying heartbeat twin was found|
|5|Heartbeat Twin heartbeat is shown and felt|
|6|Heartbeat Twin and user diagrams shown on monitor and printed|
### Log
All users' hearbeats are logged in jsonl format and then parsed with the python json library. Here are the first 3 entries:
```json
{"id": 1, "bpm": 72, "intervals": [828, 833, 831, 818, 824, 839, 841, 831, 838, 835, 834, 821, 826, 833, 827, 834]}
{"id": 2, "bpm": 72, "intervals": [841, 895, 840, 771, 828, 891, 839, 787, 842, 878, 836, 782, 833, 880, 832, 768]}
{"id": 3, "bpm": 96, "intervals": [634, 650, 626, 603, 633, 644, 633, 614, 625, 641, 627, 606, 618, 639, 631, 598]}
```

## Blogpost for more detail
https://app.notion.com/p/scottpetersen/Gabriel-Heartbeat-twin-43c1da996fce80dda4f2fc4a7b8eb69e?v=36c1da996fce83d9abb108b9cd0c6c49&source=copy_link