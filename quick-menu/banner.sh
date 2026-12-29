# webos-multiview { the same, but it reads all apps on screen: side by side there are several, and closing one of them would end that
refresh() {
  n=0
  while [ $n -lt 2000 ]; do
    L=$(stale); [ -z "$L" ] && return
    FG=$(ask getForegroundAppInfo '{"extraInfo":true}' | grep -oE '"appId" *: *"[^"]+"' | cut -d'"' -f4 | tr '\n' ' ')
    # While several are on, or being set up, nothing is closed at all.
    MV=$(luna-send -w 3000 -n 1 luna://com.webos.service.multiviewcontroller/getStatus '{}' 2>/dev/null | tr -d '\r\n ')
    case "$MV" in *'"processing":"not_multiview"'*) ;; *'"processing":'*) FG= ;; esac
    [ -n "$FG" ] && for a in $L; do
      case " $FG" in *" $a "*) continue ;; esac; ask closeByAppId "{\"id\":\"$a\"}" >/dev/null; echo "$(date '+%F %T') banner: closed $a once (in front: $FG)" >> $D/log
    done
    n=$((n+1)); sleep 30
  done
}
# } webos-multiview
