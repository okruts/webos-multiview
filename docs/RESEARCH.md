# What the TV can do, and how we know

Measured on an OLED42C34LA (C3, chip O22N, firmware 43.21.71, webOS 11.2, kernel 6.12) from 2026-12-25 to 27. "Measured" means read from the scaler
chip's own frame counters and error messages while the split was on screen, not from the TV's status calls (those report wishes).

## Panes
- LG's window manager (`com.webos.surfacemanager/setMultiViewLayout`) accepts any rectangles, live, for any number of apps:
  `{"mode":"sxs","deviceOrientation":"landscape","apps":[{"appId","order","x","y","width","height","controlMode":false}]}`, in 1920x1080 units.
- LG's Multi View service starts 3 and 4 apps when `luna_info_getSupportMultiScreen` answers yes. LG switches it on for the 2024 "O24" OLEDs only
  (`supportMultiScreen` in `/etc/webos-profile`), the code is the same. Default places: 3 = two small left + one tall right; 4 = 2 x 2.
- The size an app gets at the start is what a web page is laid out for; a later layout only scales its picture. So start in an order that
  gives the page a pane of about the right shape, then move the panes.
- An app started after the split (not through `launchApps`) is pushed out after ~1.5 s.

## Up to four HDMI inputs in one frame (2026-12-27)
What LG's software offers is a main window (chip path 0) and one second window (path 4 "PIP", or path 1 "PBP"). A `<video>` in a third pane next to two
HDMI panes ended the split. Pages, canvas, WebGL and WebRTC run in the graphics layer (Chromium 132, 60 fps), 1920x1080 for the whole screen.
Every one of the chip's other paths can write into the main window's frame buffer instead (`tv/compose.py`, `docs/scaler-compose.S`):
- **Capture**: five units (registers 0xcc840200 + 0x100 n; measured size at +0x5c). Which receiver *clocks* which unit: 0xcc850010, 4 bits per unit, value =
  receiver + 2. Which receiver's *data* it takes is another field: receiver x 2 in the path's record (+0x6c bits 0-3). LG's driver (`DE_REG_O22_CviMap`)
  sets unit 2 to the second input and all others to the main one; above 600 MHz units 0 and 1 share one signal ("hdmiMerge").
- **Main window** (path 0): its frame buffer (three or four frames, 3840 x 2160 each) is filled from the top left whatever the input sends. Everything behind
  the capture is worked out from "ippOut" (record +0x1a0) in a row of functions: 3840 x 2160 from 0x40003718 on, the picture's own size again before
  0x400161a8. The picture's own place comes from a second buffer description (main + 0x200). This path has two pairs of writers
  (addresses at 0xcc8c2b2c / 2e0c and 0xcc8c2bcc / 2eac), set by two calls of the same function (0x4000e694, first argument 6 and 0x28): both have to get
  the pane's place. With only the first one moved the second leaves a ghost in wrong colours at the left; with the second one switched off half of the
  colour of a 60 Hz picture is missing, in lines, at about every other start.
- **One frame for all**: the display reads one of the frames of the main window, the others would write into another one. With three frames a pane was
  updated only about 40 times a second although the chip counted 119. So all four frame addresses are the same.
- **Way 1** = path 1. `MCU_DE_IO_SetWinPortSrc` (ioctl 0x40146114 on `/dev/lg/de0`: window, 6 = HDMI, channel, port, port) with window 2. A table (0x50202998 +
  (type x 5 + channel) x 4) gives capture unit 2 for every channel but 0; its entry for channel 3 is changed to unit 1. Limit of 1920 x 1080: 0x40003568.
  The call that closes the free path when another window opens: 0x5028f670.
- **Way 2** = path 2 "S0", with which LG makes a tiny copy of every main picture. Its task (0x50260480) waits for a start flag from the main window's task. Here
  it sets that flag itself after each picture. It has less than 0.5 ms for that: at LG's priority the main window's task went first now and then, and the
  picture was torn for 0.8 s every 8 s (the two inputs' beat). With its priority above the main one's: none in 460 screenshots.
- **Way 1 has the same problem** (found 2026-12-29 by a user who saw "noise like an old TV"): its task, `IPP1_TASK`, has priority 13, the main window's 15. When both computers'
  pictures end at the same moment (every 21 s) the pane's picture went to a wrong place for a picture or more: all of it sideways. Rare with 128 lines between two
  pictures (1 of 2600 screenshots), 16 times in 13 beats with 90 lines. With the ways' tasks first: none in about 80 beats (4700 screenshots; one was not clear), and the main picture did not suffer. `turns()` in compose.py.
  The chip's tasks (chain at record + 8, name + 0x38, entry + 0x28, priority + 0x30, highest 15): IPP0 15, IPP1 13, IPP2 12, IPP3 11, ND0 9, ND1 8, ME0 7, ME1 6, FMS 5, IPP4 3,
  PQ 2, LOOP 1. Way 3 (IPP3) is still behind the main one: not seen to fail, not tested for this.
- **Torn when something moves**: one frame for all means that the display overtakes the writer, or the other way round, once per beat. How long that is seen depends only on
  the pace of the lines: 2160 lines in 7.87 ms (2288 lines per picture) against the display's 8.00 (2250) = 0.34 s every 21.4 s, measured with a strip that has another
  shade in every picture. With 2250 lines (`PACE` in edid.py) only the top 16 lines are one picture late for a moment. Used with two computers; not measured with more.
- Ways 1 and 2 only write complete pictures: with a size smaller than the signal they count pictures, but nothing arrives in the frame.
- **Way 3** = path 3, LG's screen recorder (`MCU_DE_IO_RunFrameForWebOS`). Console `VTG 3 2 2` = from unit 3, one frame, `VTG 0 0` = off. It makes every
  picture as large as its settings say (0x3ffe29fc + 0x28; LG: 1920 x 1080): a 1200 x 720 pane showed a piece of an enlarged picture, with the colour of the
  part that did not fit on its left. For every picture the settings are compared with a master copy and put back, unless the last argument
  ("freeze", + 0x14) is not 0; 1 holds the picture; 2 does neither. The only way that can write a piece of a signal, so it paints the black. After
  `VTG 0 0` it goes on for some pictures, at LG's size: send it below the visible frame first. Unit 3 halves the picture:
  size register +0x08 doubled, +0xac bit 31. Its task forces 4:2:0 (0x40008a64) and drops a picture when the last one is not reported finished, at
  120 Hz every other one (0x40008b80). At most 1080 lines. LG's window manager takes a small screenshot every two seconds, which takes this path away:
  `captureservice` is stopped (SIGSTOP) meanwhile.
- **Whose memory** (2026-12-28; `/proc/hma/status`, `/proc/hma/<pool>/status`): the colour half of the main window's frame is in `vpb8k` (146 MB from 0x69800000), which LG
  gives back to Linux when the main window closes, for example when Home opens. The brightness half is in memory Linux never gets. `DE_IO_SetWinPortSrc` first tells the
  chip (message 0x59, size 0), waits 40 ms, then frees it. The chip then refuses addresses in it (range at 0x50395cc4 / cc8), but a writer that has no new address goes on
  with its last one: our ways did, for the half second until the service noticed, into the memory of other programs. Seen as crashes of two programs within 0.3 ms, 65 ms
  after "free shared-pool" in the kernel log, at 3 of 7 presses of Home. Now the chip's function for that message (0x5028dc54) sends all writers to the brightness half
  (`guard()`): measured 60 ms before the memory is free, no crash in 14 presses. Addresses of the writers: main 0xcc8c2b2c, 2bcc; way 1 31cc; way 2 316c; way 3 31ac;
  colour + 0x2e0 each.
- **Way 3's own memory** has 8 + 4 MB (`de-vt-m0`, `de-vt-m1`), enough for LG's 4:2:0. In 4:4:4 its first pictures did not fit: it is sent below the visible frame before it starts.
- **Format**: no compression (LG's own debug switches 0x3fffaa68, 0x3fffaa6c), only then a picture can start anywhere. 10 bit frames pack the colour in units
  of 32 bytes: a pane can only start at multiples of 128 pixels. Layouts with other panes use 8 bit frames (0x3fffaa84).
- **Mute**: a path writes black instead of its input (0xcc8c0630 / 0830 / 0a30). LG's code sets that register when a path starts, so set it after that.
- **Colour of the main picture**: LG works in 4:2:2 at 1440 x 1080, and now and then when it notices late that a signal is RGB (seen with a Mac: record +0xc = 0x25
  instead of 0x2a): then colours are wrong, in streaks. Set: record +0xc = 0x2a, capture description (0x3ffe2b24) words 8 and 10 = 2.
- **LG's picture settings** (sharpness, gamut, colour temperature) are those of the main window's input, for the whole screen.
- **Not accepted as main window**: 1200 x 720 at 120 Hz ("no signal" in LG's software, the chip shows it); at 60 Hz it is.
- **LG's window shape**: whenever LG touches the main window (also when it takes `blankVideo` back) it applies the input's own aspect setting again. All panes were
  squeezed to 4:3 until the shape was written again.
- Four computers, 1920 x 1080 each, and a playing video in LG's second window: 118.7 / 118.8 / 118.8 / 118.8 / 59 frames/s, 4:4:4, no errors.
- Reading registers that do not exist (0xcc840000, 0xcc840700) restarts the TV. Only touch what LG's code uses.

## Picture in picture
- It is LG's second window (path 4) with a small rectangle in `setMultiViewLayout`. Order: the front window first, but for two inputs the main one first: LG
  makes the first input in the list its main window.
- In full colour the second window needs RGB converted to YCbCr. LG keeps eight records for that (0x5039e590 + 0x3c n) and takes another one now and
  then: with only the first one changed the picture was green sometimes.
- LG refuses a second window next to a 4K input above 60 Hz (`Multiview cannot be launched for restriction`).
- `closeMultiview` is only obeyed in the name of the current main window; for any other app it answers "true" and does nothing.

## Sound
ALSA mixer controls `Adec Stop`, `Adec Disconnect`, `Adec Connect`, `Adec Codec`, `Adec Start`, each a pair "decoder, value"; for Connect the value is 5 + receiver. The state
is in `/proc/lgtv-driver/audio/adec.pN`. So the main window's sound can come from any receiver, on screen or not (checked with a 1 kHz tone, recorded in the TV).

## The chip's console
- `/proc/lg/de/command` takes commands, the answers come in the kernel log. While `ipc log` is 0 the chip keeps its own messages (about a hundred) and hands
  them over first when it is 1 again, 20 ms each: an answer can take seconds, and can belong to an older question.
- `wr` needs no pause, but prints a line for every word. The word at 0x50236c90 is the print function for `rd` and `wr`: with one that does nothing 400
  writes take no time. The word at 0x503a2a70 is the level of LG's messages (0 = all, 4 = nearly none).
- **`/proc/lg/de/status` must not be read while a window opens or closes.** Reading it switches the picture hardware on and off (`DE_IO_Resume(1)` ... `(0)`).
  With `cat` in a loop during the end of a split the TV restarted at the third try; the kernel's last words were `hma_pool_info: no such pool`. The
  chip's version comes from the console's `ver` instead.

## 120 Hz: how wide
LG's rule for "one path is enough" is width x height x Hz <= 3840 x 2160 x 64 (`ruleHfrModeDetect::lg_rule_hfr`), else the main window
reserves the second scaler and Multi View refuses. The real limit, one HDMI 2.0 input as main window next to a playing 60 Hz video:

| Main window | Blanking (px, lines) | Clock | Result |
|---|---|---|---|
| 1920x2160@120 | 160, 128 | 571 MHz | 118.8 frames/s, 4:4:4, no errors |
| 2048x2160@120 | 80, 128 | 584 MHz | 118.7, 4:4:4, no errors |
| 2160x2160@120 | 80, 70 | 599.4 MHz | 118.7, 4:4:4, no errors |
| 2176x2160@120 | 80, 55 | 599.6 MHz | 118.7, 4:4:4, no errors |
| 2208x2160@120 | 80, 20 | 598.5 MHz | fails: 2141-2148 of 2160 lines done when the frame ends, picture muted |
| 2208x2160@110 | 80, 200 | 594 MHz | 108.7 with errors: in-between rates do not fit the 120 Hz panel |
| 3840x2160@120 4:2:0 | | 594 MHz | needs "hdmiMerge"; the second window is refused |

As second window next to an input without a signal (`tv/scaler.py` active): 1440, 1680 and 1920 x 2160 at 120 Hz, each 118.7-118.8 frames/s,
4:4:4, no errors. Both windows at 120 Hz at once: 1920 + 1920 measured on 2026-12-22 (118.6 / 118.8), 2160 + 1680 not yet.

(118.7 is 120: the chip's millisecond clock runs 1 % off.) So over HDMI 2.0 (600 MHz) a pane can be 2176 wide at 120 Hz.
Open: an HDMI 2.1 (FRL) signal above 600 MHz next to a second HDMI input. The chip then joins its HDMI capture units ("hdmiMerge"), which
probably takes the second input's. Needs two computers to test.
VRR also reserves the second scaler, so the split's mode lists do not offer it.

## Quality
- LG's normal split ("pbp") shows half the lines, half the frames above 60 Hz and 4:2:2. "pip" keeps everything for the main window.
- The second window: LG's chip firmware allows 1920x1080, 60 Hz, 4:2:0. `tv/scaler.py` lifts that in the chip's memory
  (2160 lines, 120 Hz, 4:4:4; measured 118.8 frames/s on 1920x2160). Only for known chip firmware versions.
- The second window keeps at most 1920 columns, so the wider pane must be the main window.

## Videos of apps
- Every video of an app has a player process of its own (`starfish-media-pipeline`; some apps, like YouTube, have the player inside). Its library
  `libav-connector.so` asks `multiviewcontroller` for the split and `videooutputd` for a window: MAIN or SUB0.
- Which of the two is decided by name, not by the order in the split: `MultiviewConnector::getAppPriority` goes through 17 names (livetv, hdmi, usbc, dp,
  youtube, lgchannels, browser, airplay, miracast, chromecast, camera, twitch, tiktok, spotify, lgshop, chromecast-settings, mediadiscovery). The first one
  found is MAIN, the next SUB0. Any other app gets -1, "Invalid status": the player goes on playing without a window, and because a web app is see-through where
  its video belongs, one sees the picture behind it. LG's own Multi View does the same with such an app. Found with MEGOGO on 2026-12-29.
- With "the next place" instead of -1 (one instruction, in memory) it takes SUB0 like YouTube, also when it was already playing full screen.
- The second window is always drawn in front of the main one, and an input is first by name. So for an input in front of an app both are told the other way round
  (`Players.under`): the app gets MAIN, the input SUB0. The scaler changes for the second window must stay off then, or the app's picture turns green.
- LG numbers the windows of a split in the order they were last placed, the one in front first, and says by number which one is heard (`audioOutList`; two while mixing).
  The toolbar at a window (`starfish_flutter_systemui`) uses `switchAudio`, `setMixAudio {index, audioProperty: audio_mixing | normal}`, `closeApp {appId}`, and starts
  `com.webos.app.multiviewsettings {appId, loc}` for "...". That app has a tile, so the application manager does not read its description again.
- What does not help: another order in the split, pausing, `com.webos.media/setSink` (refused in a split, ends the player outside of one), adding the app to the
  Multi View list of `com.webos.service.systemprofile`.
- A split cannot be started while the main input sends 4K at 120 Hz ("restriction"). Coming from another layout it can end up at that, and works.

## Mode lists (EDID)
- `/proc/lg/hdmi20/port<N>/edid_file_rw` reads and writes an input's EDID as text (512 bytes); V4L2 control 0x985909 (`V4L2_CID_EXT_HDMI_HPD`,
  {port + 1, 2}) on the `hdmi20_v4l2` device makes the computer read it again. N is not the HDMI number: the CEC address in the EDID tells.
- KDE Plasma (KWin 6.8) switches to the preferred mode by itself and remembers mode and scale per identity (maker, product, serial number).
- KWin takes a screen of about 28" and more for a TV across the room and picks huge text; at 144 dots per inch it picks 150 %.
- `getAllInputStatus` knows for every input, also those not on screen, whether a signal is there (`hdmiSignalExist`).
- LG's `usageType: dual_monitor` rewrites the EDIDs of all inputs. Without it LG still does so for inputs with a picture: opening a split switches their
  "game optimisation" and FreeSync off, and `eim` writes an EDID for every such setting (`InternalInterface::interface_eim_updateEdid`).
- `/proc/lg/hdmi20/port<N>/status` shows the signal and clock of every receiver, also of inputs not on screen.

## Finding the scaler's addresses for another firmware
- The chip's program is part of the TV's kernel image (kernel slot A, LZ4). `/proc/lg/de/command` is its
  console: `ipc log 1`, then `ver` prints its build, `curr 0` and `curr 4` print the two windows into the kernel log (`ippOut` = the size it really works with, `picCnt` =
  frames), `aeo 0` opens memory for `rd` and `wr`.
- It is Xtensa code full of debug texts. Landmarks for the values in `scaler.py`: the PIP size function (table of width and height modes, constant
  1920x1080), "sub path" frame buffer setup, and the comparison with 6150 (61.50 Hz) that drops every other frame.
- Check every word with `rd` before writing it. A pointer to memory that was not read back first crashed the chip.
