# webos-multiview

**Two, three or four computers side by side on one LG TV, each in its own sharp pane.** For rooted LG webOS TVs, controlled with the TV's remote.

![Four computers on one TV](docs/images/four.jpg)

LG's own Multi View shows two sources, with half the lines and at 60 Hz. This shows up to **four HDMI inputs at once, at up to 120 Hz and in full colour**, and a video in front
of them if you like. Every computer is told the exact size of its pane over the HDMI cable and changes to it by itself, so the TV scales nothing and nothing has to
be installed on the computers.

## What it does

- **Any mix of sources**: up to four HDMI inputs, plus an app like YouTube or a web page (a dashboard, a camera).
- **18 layouts**, from two equal halves to one big and three small panes, big side left or right.
- **Picture in picture** in front of any layout, or of one full screen source: three sizes, any corner or the middle, changed at any time.
- **Sound from any pane**: press OK on it. LG's own toolbar at a window works too: sound, both sounds mixed, close.
- **Home does not end it**: open an app, press Back, and the split is there again in about 3 seconds.
- **Controlled from** the [quick menu](#the-menu-on-the-tv) on the TV, [Home Assistant](homeassistant/README.md), or a terminal.
- **LG's software stays as it is**: no file of LG's is changed, and switching the TV off ends every split without a trace.

| Work left, notes right (69 \| 31) | A video in front (50 \| 50) |
|---|---|
| ![A wide and a narrow pane](docs/images/wide.jpg) | ![Picture in picture](docs/images/pip.jpg) |

<sub>What the computers show in these pictures is made up. Places, sizes and the menu are the real ones.</sub>

## Layouts

![All layouts](docs/images/layouts.svg)

Panes up to 2160 pixels wide run at 120 Hz, wider ones at 60 Hz: that is what an HDMI 2.0 signal can carry.

## Will it work on my TV?

It was made and tested on **one** TV: an **LG C3 (OLED42C3, webOS 26, firmware 43.21.71)**. You need:

- a rooted TV ([webosbrew.org](https://www.webosbrew.org)) with Homebrew Channel and its SSH server switched on,
- LG's Multi View, and python3 on the TV.

On another model or firmware, parts that are not recognised are left out instead of guessed. Expect two inputs then, with less detail. This looks at your TV and
changes nothing:

    ./install.sh root@<tv address> check

Please [open an issue](../../issues) with its output, also when all is well: that is how more TVs get supported.

## Install

On a computer in the same network:

    git clone https://github.com/okruts/webos-multiview
    cd webos-multiview
    ./install.sh root@<tv address>

That is all for a terminal or Home Assistant. For the remote, add the menu below. To update, `git pull` and run the same command again. To remove it:
`./install.sh root@<tv address> remove`.

## The menu on the TV

![Choose a layout, choose what each pane shows, control the split](docs/images/menu.png)

The Split screen page is an addition to **[webos-quick-menu](https://github.com/Luciano-Gert/webos-quick-menu) by [Luciano Gertrudes](https://github.com/Luciano-Gert)**, a fast
replacement for LG's quick menu that opens with the Settings button. It is a project of its own and well worth having without this one.

1. Install **Quick Menu 1.6.0 or newer** on the TV, as [its README](https://github.com/Luciano-Gert/webos-quick-menu#readme) says: with the remote, from Homebrew Channel.
2. Run `./install.sh root@<tv address>` from above. It finds the menu and adds the page to it.

The other way round works too: run step 2 once more after installing the menu. **Quick Menu can be updated as usual**, from the menu itself or with its app: an update takes the
page out, and it comes back by itself within a minute.

Three extras, if you want them: the remote's **Input button** opens the inputs and Split screen instead of LG's list, **"..." on LG's toolbar** at a window of a split opens
Split screen at that window instead of LG's options, and [Glasshouse](https://github.com/rorygallagher2024/glasshouse) Home gets a tile that leads back to a waiting split.

    ./install.sh root@<tv address> extras input toolbar glasshouse      # or some of them, or: extras none

> **Split screen is gone from the menu** after its update to 1.5.0 or newer? You have webos-multiview from before 29 December 2026. `git pull`, run `./install.sh root@<tv address>`,
> and update Quick Menu if it is older than 1.6.0. More in [quick-menu](quick-menu/README.md#split-screen-is-not-in-the-menu).

**With the remote:** Settings button > *Split screen* > a layout > what each pane shows > a picture in picture, or none. While a split is on, the same button opens a map of
it: OK on a pane gives it the sound; below are the rows to change what it shows, change the size and the position of the picture in picture, swap, or end it.

## In a terminal

    python3 /var/lib/webos-multiview/tv/split.py start 50 hdmi1 hdmi2
    python3 /var/lib/webos-multiview/tv/split.py start 2x2 hdmi1 hdmi2 hdmi3 hdmi4 pip=YouTube,c,s
    python3 /var/lib/webos-multiview/tv/split.py stop

Also `sound 2`, `pip tl l` (top left, large), `full 1`, `swap`, `resume`, `status`, `layouts`. Your own web pages and apps for the menu go into
`/var/lib/webos-multiview/config.json`: `"pages": {"Dashboard": "http://192.168.0.2:8123"}`. Run `install.sh` once more after a change.

## Text not sharp? Colours off?

Open [`tuning/chart.html`](tuning/chart.html) on the computer in the pane: it shows what is wrong. Then see the notes for [macOS](tuning/macos/README.md),
[Windows](tuning/windows/README.md), [Linux](tuning/linux/README.md) and [the TV](tuning/README.md#on-the-tv).

## Is it safe?

It changes values in the memory of LG's running software and of the TV's picture chip, and only where it recognises the exact version. Nothing is flashed and no file of LG's is
changed, so the power cord brings everything back. While it was being developed, mistakes did crash the chip or restart the TV a few times; the known causes are fixed. It is a hobby
project, without any warranty. The program on the TV opens no network port and sends nothing anywhere.

## Limits

- One moving picture besides the HDMI inputs: an app, or an input as picture in picture. Web pages: two. Tested with YouTube and MEGOGO; other apps should work the same way.
- The TV's picture settings are those of the largest pane's input, for the whole screen.
- Fast movement can show a fine horizontal tear in the panes next to the largest one.
- With four inputs the TV cannot take screenshots. No VRR and no Dolby Vision in a split.
- A start takes 5 to 10 seconds, up to 30 right after switching the TV on. A Mac with its lid closed locks when its screen changes.
- Not tested: HDMI 2.1 signals inside a split.

## What is where

| Folder | |
|---|---|
| [`tv/`](tv) | the program that runs on the TV. It is all you need |
| [`quick-menu/`](quick-menu/README.md) | the Split screen page for webos-quick-menu, what keeps it there, and two extras |
| [`homeassistant/`](homeassistant/README.md) | an app for Home Assistant |
| [`tuning/`](tuning/README.md) | sharp text and right colours on macOS, Windows, Linux and the TV |
| [`docs/`](docs/ARCHITECTURE.md) | how it works, how to add a TV, and [what was measured](docs/RESEARCH.md) |
| [`test/`](test) | `python3 test/test_all.py`, runs without a TV |

## Thanks

- [webos-quick-menu](https://github.com/Luciano-Gert/webos-quick-menu) by Luciano Gertrudes and contributors: the menu this lives in.
- [Glasshouse](https://github.com/rorygallagher2024/glasshouse) by rorygallagher2024: the home screen the optional tile is for.
- [webosbrew](https://www.webosbrew.org): root access and Homebrew Channel.

[MIT license](LICENSE). Contains no LG software. Not affiliated with LG Electronics.
