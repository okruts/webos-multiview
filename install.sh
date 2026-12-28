#!/bin/sh
# webos-multiview on a rooted LG TV.
#   from a computer:  ./install.sh root@<tv address>            install or update (extra ssh options: SSH_OPTS="-i key")
#                     ./install.sh root@<tv address> remove
#                     ./install.sh root@<tv address> allow "ssh-ed25519 AAAA... name"   this key may control the split, nothing else
#   on the TV:        sh install.sh [remove | check]
# Goes to /var/lib/webos-multiview. Nothing of LG's is changed and nothing starts with the TV: the program only runs while a split is made.
set -e
ROOT=/var/lib/webos-multiview; MENU=/var/lib/webos-quick-menu
case "$1" in *@*)
  tv=$1; shift; cd "$(dirname "$0")"
  case "$2" in *"'"*) echo "not a public key"; exit 1 ;; esac
  tar czf - --exclude=__pycache__ tv install.sh example-config.json LICENSE | ssh $SSH_OPTS "$tv" "d=\$(mktemp -d) && tar xzf - -C \$d && sh \$d/install.sh $1 '$2'; r=\$?; rm -rf \"\$d\"; exit \$r"
  exit ;;
esac
exec </dev/null   # luna-send says nothing when its input is a closed pipe
which luna-send >/dev/null 2>&1 || { sed -n '2,6s/^# \{0,1\}//p' "$0"; exit 1; }
[ "$(id -u)" = 0 ] || { echo "needs root"; exit 1; }

check() {   # what this TV can do, before anything is changed
  which python3 >/dev/null 2>&1 || { echo "no python3 on this TV: not possible"; exit 1; }
  python3 -B "$1/tv/check.py"
}
page() {    # the row in the quick menu
  [ -d $MENU/app ] || { echo "quick menu: not installed, use split.py or Home Assistant"; return; }
  [ -s $MENU/app/split.js ] || { echo "quick menu: this version has no Split screen page"; return; }
  mkdir -p $MENU/app/mine; python3 -B $ROOT/tv/split.py menu > $MENU/app/mine/split.js && chmod 644 $MENU/app/mine/split.js
  sh $MENU/quick-menu.sh reload; echo "quick menu: Split screen is there"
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
    rm -rf $ROOT /tmp/webos-multiview $MENU/app/mine/split.js; [ -d $MENU/app ] && sh $MENU/quick-menu.sh reload; echo removed ;;
  install)
    HERE=$(cd "$(dirname "$0")" && pwd); check "$HERE"
    [ ! -S /tmp/webos-multiview/socket ] || python3 -B $ROOT/tv/split.py stop >/dev/null 2>&1 || true       # a running split uses the old version
    systemctl stop webos-multiview.service 2>/dev/null || true
    if [ "$HERE" != $ROOT ]; then
      mkdir -p $ROOT; rm -rf $ROOT/tv; cp -R "$HERE/tv" "$HERE/install.sh" "$HERE/example-config.json" "$HERE/LICENSE" $ROOT/
      [ -f $ROOT/config.json ] || cp $ROOT/example-config.json $ROOT/config.json
    fi
    python3 -B $ROOT/tv/split.py layouts >/dev/null || { echo "config.json has a mistake"; exit 1; }
    page; sync; echo "installed: python3 $ROOT/tv/split.py start 50 hdmi1 hdmi2" ;;
  *) sed -n '2,6s/^# \{0,1\}//p' "$0"; exit 1 ;;
esac
