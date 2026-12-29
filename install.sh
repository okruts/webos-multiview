#!/bin/sh
# webos-multiview on a rooted LG TV.
#   from a computer:  ./install.sh root@<tv address>            install or update (extra ssh options: SSH_OPTS="-i key")
#                     ./install.sh root@<tv address> extras input glasshouse    also: the Input button opens the split screen, a tile on Glasshouse Home (or: extras none)
#                     ./install.sh root@<tv address> remove
#                     ./install.sh root@<tv address> allow "ssh-ed25519 AAAA... name"   this key may control the split, nothing else
#   on the TV:        sh install.sh [remove | check]
# Goes to /var/lib/webos-multiview. Nothing of LG's is changed, and the program only runs while a split is made. If webos-quick-menu is on the TV, the
# Split screen page goes into it, and a small script starts with the TV that puts it back after an update of the menu (quick-menu/menu.sh).
set -e
ROOT=/var/lib/webos-multiview
case "$1" in *@*)
  tv=$1; what=$2; shift; [ $# = 0 ] || shift; cd "$(dirname "$0")"
  case "$what$*" in *"'"*) echo "not possible: '"; exit 1 ;; esac
  tar czf - --exclude=__pycache__ --exclude=quick-menu/test tv quick-menu install.sh example-config.json LICENSE | ssh $SSH_OPTS "$tv" "d=\$(mktemp -d) && tar xzf - -C \$d && sh \$d/install.sh '$what' '$*'; r=\$?; rm -rf \"\$d\"; exit \$r"
  exit ;;
esac
exec </dev/null   # luna-send says nothing when its input is a closed pipe
which luna-send >/dev/null 2>&1 || { sed -n '2,7s/^# \{0,1\}//p' "$0"; exit 1; }
[ "$(id -u)" = 0 ] || { echo "needs root"; exit 1; }

check() {   # what this TV can do, before anything is changed
  which python3 >/dev/null 2>&1 || { echo "no python3 on this TV: not possible"; exit 1; }
  python3 -B "$1/tv/check.py"
}
case "${1:-install}" in
  check) check "$(cd "$(dirname "$0")" && pwd)" ;;
  allow)
    case "$2" in *'
'*) echo "one key at a time"; exit 1 ;; ssh-*' '*|ecdsa-*' '*) ;; *) echo "not a public key"; exit 1 ;; esac
    f=/home/root/.ssh/authorized_keys; mkdir -p /home/root/.ssh; touch $f; chmod 600 $f; k=$(echo "$2" | cut -d' ' -f2)
    grep -qF "$k" $f || echo "restrict,command=\"python3 $ROOT/tv/split.py ssh\" $2" >> $f; echo "allowed" ;;
  remove)
    [ -d $ROOT ] || { echo "not installed"; exit 0; }
    python3 -B $ROOT/tv/split.py stop >/dev/null 2>&1 || true; systemctl stop webos-multiview.service 2>/dev/null || true
    python3 -B -c "import sys; sys.path.insert(0, '$ROOT/tv'); import pages; pages.remove()"
    [ ! -s $ROOT/quick-menu/menu.sh ] || sh $ROOT/quick-menu/menu.sh off
    rm -rf $ROOT /tmp/webos-multiview; echo removed ;;
  install|extras)
    HERE=$(cd "$(dirname "$0")" && pwd); check "$HERE"
    [ ! -S /tmp/webos-multiview/socket ] || python3 -B $ROOT/tv/split.py stop >/dev/null 2>&1 || true       # a running split uses the old version
    systemctl stop webos-multiview.service 2>/dev/null || true
    if [ "$HERE" != $ROOT ]; then
      mkdir -p $ROOT; rm -rf $ROOT/tv $ROOT/quick-menu; cp -R "$HERE/tv" "$HERE/quick-menu" "$HERE/install.sh" "$HERE/example-config.json" "$HERE/LICENSE" $ROOT/
      cp $ROOT/tv/icon.png $ROOT/quick-menu/inputs/
      [ -f $ROOT/config.json ] || cp $ROOT/example-config.json $ROOT/config.json
    fi
    python3 -B $ROOT/tv/split.py layouts >/dev/null || { echo "config.json has a mistake"; exit 1; }
    if [ "$1" = extras ]; then
      for e in $2; do case $e in input|glasshouse|none) ;; *) echo "not known: $e. There is: input, glasshouse, none"; exit 1 ;; esac; done
      echo "$2" | tr ' ' '\n' | grep -v none > $ROOT/extras || true
    fi
    sh $ROOT/quick-menu/menu.sh on || true; sync; echo "installed: python3 $ROOT/tv/split.py start 50 hdmi1 hdmi2" ;;
  *) sed -n '2,7s/^# \{0,1\}//p' "$0"; exit 1 ;;
esac
