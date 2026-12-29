# Architecture

    quick menu ─┐
    terminal  ──┼─> split.py on the TV ──> LG's services, HDMI receivers, scaler chip
    Home       ─┘        │
    Assistant            └─ over the HDMI cable: "this screen is 2160 x 2160, 120 Hz" ──> the computers change by themselves

**One rule: the TV decides and does everything.** Whoever asks (menu, Home Assistant, terminal) sends one command and reads one state.

| Part | Where | Needed? | Does |
|---|---|---|---|
| `tv/` | on the TV, `/var/lib/webos-multiview` | yes | all of it. One service (11 MB, 0.5 % of a processor core), only while a split is on |
| `quick-menu/` | on the TV, inside webos-quick-menu | no | a page that calls `split.py` and shows `state.json`; `menu.sh` puts it into the menu, and back after an update of that |
| `homeassistant/` | HA app | no | MQTT entities; passes commands over SSH with a key that can run nothing but `split.py` |
| `tuning/` | - | no | nothing to install. Notes per operating system, a test chart, text sizes for macOS |

## Why the computers need nothing
A computer picks its resolution from the list of modes the screen announces (EDID). The TV announces, per input, a list with exactly the pane's size
and pulls "hot plug" once: to the computer that is another screen being plugged in. Each pane size has its own serial number and physical size, so
the computer
- picks the right resolution and rate (the first in the list),
- picks a sensible text size (from the size in cm, see `text_size`),
- remembers per layout what its owner changes, and has its normal settings back when the normal list returns.

## How up to four inputs get on screen
LG's software shows one input and believes that it fills the screen. In the scaler chip, that window's frame buffer has room for 3840 x 2160
whatever the input sends. The main picture is written to the place of its pane, up to three others are written next to it by ways through the chip
that LG uses for something else, and the display is told to show the whole frame (`compose.py`). LG's second window is not used for this, so it
stays free for the picture in picture. Apps and web pages are windows of LG's Multi View in front of it.

    HDMI ─ main way ─┐
    HDMI ─ way 1 ────┤ one frame of 3840 x 2160 ──> main window ─┐
    HDMI ─ way 2 ────┤                                           ├──> screen
    HDMI ─ way 3 ────┘                  LG's second window (PiP) ┤
                                        web pages (graphics) ────┘

Only one video can be in LG's second window: that is why there is one video source next to the inputs, whatever the layout. LG gives a window in a
split to 17 apps it knows by name only; `changes.py` (`Players`) opens it for every app.

## tv/
| File | Job | Knows about LG |
|---|---|---|
| `split.py` | commands, order of the steps, state, the service | |
| `layouts.py` | where the panes and the picture in picture are, which input goes which way | |
| `edid.py` | the lists of modes: timings, identity | EDID standard only |
| `hdmi.py` | write a list, pull hot plug, what an input sends | LG's HDMI driver |
| `luna.py` | the TV's services | public service names |
| `pages.py` | two tiny apps that show a web page | |
| `audio.py` | sound from any input | names of the TV's sound controls |
| `changes.py`, `memory.py` | the few places in LG's services that forbid or spoil a split | found by function name |
| `scaler.py` | the chip's console; full quality for LG's second window | addresses, per chip firmware |
| `compose.py` | up to four inputs in one frame | addresses, per chip firmware |

What depends most on the TV model is optional: `changes.py`, `scaler.py` and `compose.py` leave out what they do not recognise. Without them a split
still works, with two inputs and LG's quality (half the lines, 60 Hz).

## Steps of a start
1. `plan`: everything that can be refused, before anything is changed. 2. Changes in memory. 3. The computers' lists. 4. The main input becomes LG's
main window, and is kept black. 5. Apps, pages and the picture in picture open. 6. The frame is prepared, black where no picture will be. 7. The other inputs
are written into it. 8. The whole is shown, at once. 9. Sound.

When a step fails, everything is undone and the TV is full screen again. While a split is on the service
- is told by LG's services when something else comes to the front. One of the inputs: the split is over, everything is undone. Home or an app: state `behind`. The
  chip shows LG's windows as LG wants them, but the computers keep their mode lists (a change would switch, and lock, their screens). `resume`, or LG showing the main
  input again, makes the split anew. The main input alone does not say whether somebody chose it, so the menu and Home say `full <pane>` then;
- does not wait for a computer that is slow to wake up: after 8 s the others are shown, and it joins them when its picture is there;
- follows the signals: the pane of a computer that goes to sleep turns black, and is filled again when it wakes up. When it is the main one, another
  one takes its place, which takes a few seconds;
- looks every 12 seconds whether the chip is still as it was left.
Its log is `/tmp/webos-multiview/log`.

## Adding a TV
`install.sh <tv> check` shows what is recognised. Typical work: a firmware with other function names (`changes.py`), and the chip's addresses
(`scaler.py` and `compose.py`, one entry per build; how they were found is in RESEARCH.md). Please send the output of `check` either way.
