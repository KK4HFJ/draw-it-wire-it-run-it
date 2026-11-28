# Draw It, Wire It, Run It: the code

The example code for *Draw It, Wire It, Run It: Building Control Panels in Python with
PanelWorks* by Steve Spence, KK4HFJ. Every listing in the book is an excerpt of a file
here; the caption under each listing gives its path, such as `book/ch06/cistern_mqtt.json`.

| Folder | What |
|---|---|
| `book/ch02` ... `book/ch16` | One folder per chapter: panels (`.json` + `.py`), sketches (`.ino`, one folder each), and the fakes that stand in for the hardware |
| `book/appA` | Appendix A, the Control Cookbook: a small panel for every control |
| `book/appD` | Appendix D: the pretend thermostat |
| `tests` | The tests that check every example; `tests/host` builds ESP32 sketches for a PC |

## Getting started

1. Install PanelWorks (chapter 2): `python -m pip install "panelworks[all]"`
2. Download this repository (**Code → Download ZIP**, or `git clone`).
3. Run a panel: `python -m panelworks book/ch03/GenLog.json`

The book is written for the PanelWorks version named on its copyright page.

## Sketches and secrets

Network sketches read their Wi-Fi and broker settings from `secrets.h`, which is never
committed. Each sketch folder has a `secrets.example.h`: copy it to `secrets.h` and fill
in your own values.

## The tests

Most tests need a display (on Linux, run them under `xvfb-run -a`), and some need
Mosquitto, NUT or a C++ compiler. Each test file says what it needs at the top.

    python tests/ch16_test.py

## Licence

MIT: see `LICENSE`. Use it, change it, build things with it.
