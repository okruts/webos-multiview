# The Split screen page for webos-quick-menu

[webos-quick-menu](https://github.com/Luciano-Gert/webos-quick-menu) is made by [Luciano Gertrudes](https://github.com/Luciano-Gert) and contributors (MIT license). It replaces LG's
quick menu with a faster one. This folder adds a page to it; the menu itself is not included here.

| Part | Adds | |
|---|---|---|
| `1-split-screen` | the row *Split screen* and its page | always |
| `2-input-button` | the remote's **Input button** opens the inputs and *Split screen*, instead of LG's list | `input` |
| `3-glasshouse-tile` | a tile on Glasshouse Home that leads back to a split waiting behind it, and Back does the same | `glasshouse` |

## Add it

Made for version **1.4.2** and tested on webOS 26. From the folder of webos-multiview, with a fresh copy of the menu next to it:

    git clone https://github.com/Luciano-Gert/webos-quick-menu ../webos-quick-menu
    ./quick-menu/add.sh ../webos-quick-menu                     # the page
    ./quick-menu/add.sh ../webos-quick-menu input glasshouse    # the page and both extras

When a patch does not fit a newer version, it says so and changes nothing. Then put the menu on the TV (`all` can be any choice of its own README) and tell it about the layouts:

    tar czf - --exclude=.git -C ../webos-quick-menu . | ssh root@<tv address> 'd=$(mktemp -d); tar xzf - -C $d && sh $d/install.sh all; rm -rf $d'
    ./install.sh root@<tv address>

**Do not update the menu with its app on the TV or from its own page afterwards**: that installs the original again, without the page. Repeat the steps above instead.

## How it fits together

- `app/split.js` is the page. It uses the menu's own lists, focus and themes, and adds no request of its own while the menu opens.
- webos-multiview's `install.sh` writes `app/mine/split.js` on the TV: which layouts there are and where the program is. Without that file the row does not appear.
- The page reads `/tmp/webos-multiview/state.json` and starts `split.py`, through Homebrew Channel like the rest of the menu.
- The first part also corrects `tweaks/banner.sh`, which could close one of two apps side by side.
- Tests: copy the menu with the parts added, then `node test/split.mjs`, `test/inputs.mjs` and `test/home.mjs` as its test/README.md says.

## License

MIT, like webos-quick-menu. The patches contain some of its lines; its own notice is in [LICENSE](LICENSE).
