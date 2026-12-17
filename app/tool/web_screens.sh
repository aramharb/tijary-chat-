#!/usr/bin/env bash
# Serves the web build and takes headless Chrome screenshots of each screen.
# Usage: tool/web_screens.sh [chrome-binary]   (run from app/ after a web build)
set -euo pipefail
CHROME="${1:-google-chrome}"
OUT=tool/out/web
mkdir -p "$OUT"
python3 -m http.server 8099 --directory build/web >/dev/null 2>&1 &
SERVER=$!
trap 'kill $SERVER' EXIT
sleep 2
for route in chat laws laws/67 bookmarks about; do
  for size in 412,915 768,1024; do
    name="$(echo "$route" | tr / _)_${size/,/x}"
    "$CHROME" --headless=new --no-sandbox --disable-gpu --enable-unsafe-swiftshader \
      --hide-scrollbars --window-size="$size" --virtual-time-budget=15000 \
      --screenshot="$OUT/$name.png" "http://localhost:8099/#/$route" >/dev/null 2>&1
    echo "saved $OUT/$name.png"
  done
done
