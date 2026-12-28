# macOS

Resolution and refresh rate change by themselves. Text needs a choice: macOS draws a picture of its own size and shrinks it to the pane.

| In System Settings > Displays | Result |
|---|---|
| **Half the pane's size** (1320 x 1080 for a pane of 2640 x 2160) | one drawn pixel for each pixel of the TV: the sharpest. Large; zoom out inside the apps (Cmd and minus) |
| Any other size marked as HiDPI | a little soft: thin strokes are sharp in one place and spread over two pixels in the next. Around light text on dark there is a fine black ring. A screenshot taken on the Mac does not show it, because the picture is shrunk after that |
| Sizes that are not HiDPI | blurred |

**More sizes to choose from.** macOS offers only one or two HiDPI sizes for an unusual screen. [`text-sizes.py`](text-sizes.py) adds ten for every pane:

    python3 text-sizes.py          # on the Mac, once; with sudo if macOS says the file is not yours

It writes one file (`/Library/Displays/Contents/Resources/Overrides/…`) and keeps the original in your home folder. macOS reads it when it meets a screen for the first time, so set
`"identity": {"hdmi1": 2}` (the Mac's input) in `config.json` on the TV and start the split again.

**Good to know**
- *Yellowish colours in this pane only*: Night Shift, or True Tone with the lid open. Both change what is sent to the TV.
- *It locks at every change of layout*: with the lid closed a Mac takes a new screen for being unplugged. Going Home and back does not change its screen.
- *Black after a change*: it fell asleep. Press a key; the TV puts it into its pane by itself.
- *Some USB-C hubs* turn exactly 1920 x 2160 at 277.25 MHz into 4K at 30 Hz. The TV announces 277.24 MHz, which they leave alone.
