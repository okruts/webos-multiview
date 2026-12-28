#!/bin/sh
# Adds the Split screen page to a copy of webos-quick-menu (https://github.com/Luciano-Gert/webos-quick-menu, made for version 1.4.2).
#   ./add.sh <folder of webos-quick-menu>              the Split screen page
#   ./add.sh <folder of webos-quick-menu> input        and the Input button of the remote opens the inputs and Split screen, instead of LG's list
#   ./add.sh <folder of webos-quick-menu> glasshouse   and a tile on Glasshouse Home that leads back to a waiting split
# Several at once: ./add.sh <folder> input glasshouse. Nothing is changed when one of them does not fit.
set -e
menu=$1; [ -s "$menu/app/menu.js" ] && [ -s "$menu/quick-menu.sh" ] || { sed -n '2,6s/^# \{0,1\}//p' "$0"; exit 1; }
here=$(cd "$(dirname "$0")" && pwd); cd "$menu"; shift; parts=1-split-screen
for a in "$@"; do case $a in input) parts="$parts 2-input-button" ;; glasshouse) parts="$parts 3-glasshouse-tile" ;; *) echo "not known: $a"; exit 1 ;; esac; done
[ ! -e app/split.js ] || { echo "the Split screen page is already in there: start from a fresh copy of webos-quick-menu"; exit 1; }
try=$(mktemp -d); trap 'rm -rf "$try"' EXIT
cp -R app glasshouse tweaks test install.sh quick-menu.sh "$try/"
for p in $parts; do
  (cd "$try" && patch -p1 -s -f < "$here/$p/changes.patch") || { echo "$p does not fit this version of webos-quick-menu ($(cat VERSION 2>/dev/null)); nothing was changed"; exit 1; }
  cp -R "$here/$p/files/." "$try/"; echo "added: $p"
done
case "$parts" in *input*) cp "$try/app/icon.png" "$try/tweaks/inputs/icon.png" ;; esac
find "$try" -name '*.orig' -exec rm -f {} +
cp -R "$try/." .
cat <<'T'
Now put the menu on the TV, and tell it about the layouts:
  tar czf - --exclude=.git -C <folder of webos-quick-menu> . | ssh root@<tv address> 'd=$(mktemp -d); tar xzf - -C $d && sh $d/install.sh all; rm -rf $d'
  ./install.sh root@<tv address>
T
