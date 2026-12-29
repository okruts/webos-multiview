#!/bin/sh
# Tests of the Split screen page in a copy of webos-quick-menu, with a browser: quick-menu/test/run.sh <folder of webos-quick-menu> [test ...]
# Needs its own tools once: npm i playwright && npx playwright install chromium, in that folder or above it.
set -e
menu=$(cd "$1" && pwd); shift; OURS=$(cd "$(dirname "$0")/.." && pwd); export OURS
try=$menu/.with-split; rm -rf "$try"; mkdir "$try"; trap 'rm -rf "$try"' EXIT
(cd "$menu" && cp -R app glasshouse logo-page splash tools tweaks test install.sh quick-menu.sh LICENSE VERSION webos5 "$try/" 2>/dev/null) || true
node "$OURS/add.js" "$try/app"; ORIGINAL=$menu; export ORIGINAL; cp "$OURS"/test/*.mjs "$try/test/"; bad=0
for t in ${*:-add keep split inputs home phone}; do node "$try/test/$t.mjs" || bad=1; done
exit $bad
