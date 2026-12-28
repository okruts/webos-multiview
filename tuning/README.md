# Tuning: sharp text and right colours

Nothing here is needed to use webos-multiview. The TV tells every computer the size of its pane, and the computer changes to it by itself.
These notes are for when text looks soft, colours look off, or a computer needs a push.

**First look at the chart.** Open [`chart.html`](chart.html) on the computer in the pane, zoom 100 %, and click for full screen. It shows at a glance whether every
pixel arrives where it belongs, whether the colour is complete (4:4:4), and whether dark and light steps are right.

| Computer | Works by itself | What may need a hand | |
|---|---|---|---|
| macOS | resolution, rate | text size: only one size per pane is exact | [macos](macos/README.md) |
| Windows | resolution, rate | "Duplicate" keeps black bars | [windows](windows/README.md) |
| Linux (KDE Plasma) | resolution, rate, text size | nothing in a split; 4K 120 on AMD cards | [linux](linux/README.md) |

## On the TV
- **Sharpness: 0.** The picture settings of the largest pane's input count for the whole screen. At LG's usual 10, single pixels around letters flicker (40 to 92
  in four lines of text, 0 to 9 with sharpness 0), and nothing gets softer without it. From 25 on every letter gets a thick black and white edge.
- **The same picture mode for every input**, or colours change with the pane that is the largest. *Copy to all inputs* in webos-quick-menu does that.
- **Icon "PC"** for every computer in LG's list of inputs. All measurements here were made that way.

## In `config.json` on the TV
`/var/lib/webos-multiview/config.json`:

| Setting | Meaning |
|---|---|
| `"text_size": 150` | the text size in percent that a computer should pick by itself. It works through the size in cm that the TV announces |
| `"max_rate": 120` | 60 for computers or cables that have trouble with 120 Hz |
| `"identity": {"hdmi1": 2}` | makes the computer at this input believe that it sees new screens, so it forgets what it remembered. Count up to do it again |
