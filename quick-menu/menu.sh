#!/bin/sh
# Split screen in the quick menu of the remote (webos-quick-menu), on the TV. ../install.sh runs this.
#   menu.sh on       adds the page, and keeps it there: an update of the menu replaces its files, and this puts the page back within a minute
#   menu.sh off      takes everything out again        menu.sh status
# What to add is in ../extras:  input       the remote's Input button opens the inputs and Split screen, instead of LG's list
#                               glasshouse  a tile on Glasshouse Home that leads back to a waiting split
exec </dev/null   # luna-send says nothing when its input is a closed pipe
D=$(cd "$(dirname "$0")" && pwd); ROOT=$(dirname "$D"); HOOK=/var/lib/webosbrew/init.d/97-webos-multiview; PID=/tmp/webos-multiview-menu.pid
MENU=/var/lib/webos-quick-menu; APP=$MENU/app; G=/var/lib/tvweb; SAM=luna://com.webos.applicationManager
OLDER=io.github.lucianogert.quickmenu.panel; P=/media/developer/apps/usr/palm/applications/$OLDER; [ ! -d $P ] || APP=$P   # before webOS 26 the menu is an app of its own
NOT_YET='{"sourceId":"com.webos.service.settings","message":"Split screen does not fit this version of Quick Menu yet. Please update webos-multiview."}'
PICKER=com.webos.app.quickinputpicker; LIST=/usr/palm/applications/$PICKER
want() { grep -qx "$1" "$ROOT/extras" 2>/dev/null; }
say() { echo "$*"; [ ! -d $MENU/state ] || echo "$(date '+%F %T') webos-multiview: $*" >> $MENU/state/log; }
luna() { luna-send -w 5000 -n 1 "$SAM/$1" "$2" 2>&1; }
installed() { [ -s $MENU/state/parts ] && [ -s "$APP/menu.js" ]; }
inside() { grep -q webos-multiview "$APP/index.html" 2>/dev/null && [ -s "$APP/split.js" ]; }
# The menu is being installed or switched on right now, by its app or from itself. "watch" always runs.
busy() {
  [ -d $MENU/new ] || [ -d $MENU/old ] && return 0
  for c in $(grep -lE 'quick-?menu[^ ]*/install\.sh|quick-menu\.sh' /proc/[0-9]*/cmdline 2>/dev/null); do grep -q watch "$c" 2>/dev/null || { [ -s "$c" ] && return 0; }; done
  return 1
}
in_use() { luna getForegroundAppInfo '{"extraInfo":true}' | grep -qE 'webos\.app\.quicksettings|quickmenu\.panel'; }   # it is open: not closed under somebody's hands
reload() { if [ "$APP" = $P ]; then luna closeByAppId "{\"id\":\"$OLDER\"}" >/dev/null; else sh $MENU/quick-menu.sh reload; fi; }
version() { echo "$(cat $MENU/VERSION) $(md5sum < "$APP/menu.js")"; }

page() {
  which node >/dev/null 2>&1 || { echo "quick menu: no node on this TV"; return 1; }
  mkdir -p "$APP/mine"; python3 -B "$ROOT/tv/split.py" menu > /tmp/webos-multiview-split.js && [ -s /tmp/webos-multiview-split.js ] || return 1
  R=$(node "$D/add.js" "$APP" 2>&1) || { say "quick menu $(cat $MENU/VERSION): $R"; version > "$ROOT/no-fit"; return 1; }
  rm -f "$ROOT/no-fit"
  cmp -s /tmp/webos-multiview-split.js "$APP/mine/split.js" || { cp /tmp/webos-multiview-split.js "$APP/mine/split.js"; R="$R changed"; }
  rm -f /tmp/webos-multiview-split.js; chmod 644 "$APP/mine/split.js" "$APP/split.js" "$APP/split.css"
  # It closes inputs once after a start; the version without our part may be at it already
  case "$R" in *banner*) grep -qx banner $MENU/state/parts && (setsid sh $MENU/tweaks/banner.sh refresh </dev/null >/dev/null 2>&1 &) ;; esac
  case "$R" in *changed*) sync; reload; say "Split screen added to quick menu $(cat $MENU/VERSION)" ;; esac
}

# The Input button: the small app in "inputs" is mounted over LG's list, like the menu over LG's menu. No file of LG's is changed.
mounted() { grep -q " $LIST " /proc/mounts; }
reread() {
  luna blockSystemApp "{\"id\":\"$PICKER\",\"forceBlockSystemApp\":false}" >/dev/null
  for i in 1 2 3 4 5; do luna releaseBlockSystemApp "{\"id\":\"$PICKER\"}" | grep -q '"returnValue": *true' && return 0; sleep 1; done; return 1
}
input_off() { mounted || return 0; luna closeByAppId "{\"id\":\"$PICKER\"}" >/dev/null; while mounted; do umount $LIST || return 1; done; reread; }
input_there() { mounted && cmp -s $LIST/index.html "$D/inputs/index.html"; }
input_on() {
  input_there && return 0
  [ -d $LIST ] || { say "Input button: LG's list of inputs is no app on this TV, so it stays"; return 1; }
  input_off; luna closeByAppId "{\"id\":\"$PICKER\"}" >/dev/null
  mount --bind "$D/inputs" $LIST && reread; sleep 1
  luna getAppInfo "{\"id\":\"$PICKER\"}" | grep -q '"type": *"web"' || { input_off; say "Input button: not picked up, LG's list is back"; return 1; }
  luna launch "{\"id\":\"$PICKER\",\"params\":{\"preload\":\"full\"},\"preload\":\"full\"}" >/dev/null; say "Input button: opens the inputs and Split screen"
}
glasshouse() {   # [remove]
  [ -f $G/lib/home.js ] || { [ -n "$1" ] || say "Glasshouse is not installed"; return 0; }
  R=$(node "$D/glasshouse/add.js" $1 2>&1); echo "$R" | grep '^note' | while read -r l; do say "$l"; done
  case "$R" in *changed) $G/tvwebctl restart >/dev/null 2>&1; say "Glasshouse Home: the tile is $([ -n "$1" ] && echo gone || echo there)" ;; esac
}
# Chosen with webos-multiview before 29 December 2026, whose parts were inside the menu: they become extras, or the menu refuses to update itself.
before() {
  [ -s $MENU/state/parts ] || return 0
  [ -e "$ROOT/extras" ] || {
    : > "$ROOT/extras"; ! grep -qx inputs $MENU/state/parts || echo input >> "$ROOT/extras"
    ! grep -qs 'webos-quick-menu/glasshouse/split.js' $G/lib/home.js || echo glasshouse >> "$ROOT/extras"
  }
  ! grep -qx inputs $MENU/state/parts || { grep -vx inputs $MENU/state/parts > $MENU/state/parts.new; mv $MENU/state/parts.new $MENU/state/parts; }
}
stop_watch() { [ ! -s $PID ] || { p=$(cat $PID); grep -q menu.sh "/proc/$p/cmdline" 2>/dev/null && kill "$p" 2>/dev/null; rm -f $PID; }; }

case "$1" in
  on)
    installed || { echo "quick menu: not installed on this TV. Without it the split screen is there for a terminal and Home Assistant"; exit 0; }
    before; stop_watch; I=0; while busy && [ $I -lt 60 ]; do sleep 1; I=$((I+1)); done
    page && echo "quick menu: Split screen is there"
    if want input; then input_on; else input_off; fi
    if want glasshouse; then glasshouse; else glasshouse remove; fi
    mkdir -p "$(dirname $HOOK)"
    printf '#!/bin/sh\n# webos-multiview: keeps Split screen in the quick menu. Undo: sh %s/install.sh remove\n(setsid sh %s/menu.sh watch </dev/null >/dev/null 2>&1 &)\n' "$ROOT" "$D" > $HOOK; chmod 755 $HOOK; sh $HOOK ;;
  watch)
    stop_watch; echo $$ > $PID; REFUSED=; SEEN=
    while [ "$(cat $PID 2>/dev/null)" = $$ ]; do
      if installed && ! busy; then
        # What did not fit is not tried again until there is another version. It is said on the screen, because the row is gone from the menu then.
        inside || [ "$(version)" = "$(cat "$ROOT/no-fit" 2>/dev/null)" ] || { sleep 3; busy || in_use || page || { luna-send -w 3000 -n 1 luna://com.webos.notification/createToast "$NOT_YET" >/dev/null 2>&1; }; }
        ! want input || [ -n "$REFUSED" ] || input_on || REFUSED=1
      fi
      # An update of Glasshouse brings its own files back. It may finish first.
      if want glasshouse && [ -f $G/lib/home.js ] && ! grep -q WEBOS-MULTIVIEW $G/lib/home.js && [ "$SEEN" != "$(stat -c %Y $G/lib/home.js)" ]; then sleep 20; glasshouse; SEEN=$(stat -c %Y $G/lib/home.js); fi
      sleep 30
    done ;;
  status)
    installed || { echo "quick menu: not installed"; exit 0; }
    echo "quick menu $(cat $MENU/VERSION): Split screen is $(inside || echo not\ )there"; echo "extras: $(tr '\n' ' ' < "$ROOT/extras" 2>/dev/null)"; echo "Input button: $(input_there && echo ours || echo "LG's")"
    echo "kept there: $([ -s $PID ] && grep -q menu.sh "/proc/$(cat $PID)/cmdline" 2>/dev/null && echo yes || echo no)" ;;
  off)
    stop_watch; rm -f $HOOK; input_off; glasshouse remove
    [ ! -s "$APP/menu.js" ] || { node "$D/add.js" "$APP" remove; rm -f "$APP/mine/split.js"; reload; }
    say "Split screen taken out" ;;
  *) sed -n '2,6s/^# \{0,1\}//p' "$0"; exit 1 ;;
esac
