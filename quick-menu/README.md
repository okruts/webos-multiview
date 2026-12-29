# Split screen in the quick menu

[webos-quick-menu](https://github.com/Luciano-Gert/webos-quick-menu) is made by [Luciano Gertrudes](https://github.com/Luciano-Gert) and contributors (MIT license). It replaces LG's
quick menu with a faster one. This folder adds a page to it; the menu itself is not included here.

| Part | Adds | |
|---|---|---|
| the page | the row *Split screen* and its page, also while arranging the menu on the TV or the phone | always |
| `input` | the remote's **Input button** opens the inputs and *Split screen*, instead of LG's list | an extra |
| `toolbar` | **"..." on LG's toolbar** at a window of a split, and LG's *Multi View* app, open *Split screen* at that window, instead of LG's options | an extra |
| `glasshouse` | a tile on Glasshouse Home that leads back to a split waiting behind it, and Back does the same | an extra |

## Add it

Quick Menu **1.6.0 or newer** has to be on the TV, installed in any way its README describes. Then, from the folder of webos-multiview:

    ./install.sh root@<tv address>                              # the page; extras stay as they were
    ./install.sh root@<tv address> extras input toolbar glasshouse      # with extras, or: extras none

Tested with Quick Menu 1.6.0 and 1.6.1, on webOS 26. Before webOS 26 the menu is installed in another place; the page goes there too, but nobody has tried it yet: please report.

**Update Quick Menu whenever you like.** Its update replaces its files, and a small script (`menu.sh`, started with the TV, looks every 30 seconds) puts the page back. If a new version
is too different, the script leaves the menu alone and says so on the screen, once. Then update webos-multiview: `git pull` and the first command above.

## Split screen is not in the menu

    ssh root@<tv address> sh /var/lib/webos-multiview/quick-menu/menu.sh status

- **"No such file"**: webos-multiview is from before 29 December 2026. Its page fitted Quick Menu 1.4.2 only, and every update of the menu removed it. `git pull`, then
  `./install.sh root@<tv address>`. What you had chosen then (Input button, Glasshouse) is kept.
- **Quick Menu is older than 1.6.0**: update it, in the menu under the gear > *Info* > *Check for updates*, or with its app from Homebrew Channel. The page then comes by itself.
- **"there", but no row**: it was taken out while arranging the menu. Hold OK on a row, go to the free place at the end, and choose *Split screen*.
- **"not there"** for more than a minute: `tail /var/lib/webos-quick-menu/state/log` on the TV says why. Please [open an issue](https://github.com/okruts/webos-multiview/issues) with that.

## How it fits together

- `add.js` puts three marked pieces into the menu's files, and takes them out again byte for byte: `index.html` loads the page, `menu.js` and `pages.js` get one at their end.
- `hook.js` is the piece in `menu.js`. It wraps functions of the menu instead of changing its lines, so most new versions need nothing. If something it needs is gone, the menu is the
  original one.
- `split.js` and `split.css` are the page. It uses the menu's own lists, focus and themes, and adds no request of its own while the menu opens. `phone.js` is the row on the page for the phone.
- `app/mine/split.js` on the TV says which layouts there are and where the program is.
- The page reads `/tmp/webos-multiview/state.json` and starts `split.py`, through Homebrew Channel like the rest of the menu.
- `banner.sh` corrects a part of the menu that could close one of several inputs side by side.
- `button.html` is mounted over LG's list of inputs and LG's Multi View options, like the menu over LG's menu, and passes every call on to it. `glasshouse/add.js` puts the tile into Glasshouse, in marked pieces too.

Tests, with a copy of the menu and a browser: `test/run.sh ../../webos-quick-menu` (needs `npm i playwright && npx playwright install chromium`). GitHub runs them every day with the
newest version of the menu.

## License

MIT, like webos-quick-menu. Some lines come from it; its own notice is in [LICENSE](LICENSE).
