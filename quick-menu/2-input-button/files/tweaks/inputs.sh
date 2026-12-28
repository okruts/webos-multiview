#!/bin/sh
# The Input button opens this menu's inputs instead of LG's list. The same way as for the menu itself (quick-menu.sh): the small app in "inputs"
# is mounted over LG's, no file of LG's is changed. usage: inputs.sh on | off | status
D=$(cd "$(dirname "$0")" && pwd)
MENU_ID=com.webos.app.quickinputpicker MENU_APP=$D/inputs exec sh "$D/../quick-menu.sh" "$1"
