#!/usr/bin/env bash
# Render the mockups to PNG with headless Edge or Chrome. Usage: ./shoot.sh [browser path]
# Phone shots use 390 px iframes, because headless windows cannot be narrower than ~500 px.
set -euo pipefail
cd "$(dirname "$0")"
B="${1:-/c/Program Files (x86)/Microsoft/Edge/Application/msedge.exe}"
HERE="$(pwd -W 2>/dev/null || pwd)"
PROFILE="$(mktemp -d)"
shot() { # url out width,height
  "$B" --headless=new --disable-gpu --hide-scrollbars --user-data-dir="$PROFILE" \
    --allow-file-access-from-files --virtual-time-budget=4000 --window-size="$3" \
    --screenshot="$HERE/$2" "file:///$HERE/$1" >/dev/null 2>&1
}
host() { # file, then iframe specs "src|width|height"
  local f=$1; shift
  { echo '<!doctype html><body style="margin:0;padding:12px;display:flex;gap:12px;align-items:flex-start;background:#7d8590">'
    for spec in "$@"; do IFS='|' read -r src w h <<<"$spec"
      echo "<iframe src=\"$src\" style=\"width:${w}px;height:${h}px;border:0;border-radius:6px\"></iframe>"; done
    echo '</body>'; } > "$f"
}
for d in drawing-set flight-deck mission-report; do
  for p in team log; do for m in dark light; do
    shot "$d/$p.html?mode=$m" "$d/$p-desktop-$m.png" 1440,1500
  done; done
  host _phone.html "$d/team.html?mode=dark|390|1640" "$d/log.html?mode=dark|390|1640" \
                   "$d/team.html?mode=light|390|1640" "$d/log.html?mode=light|390|1640"
  shot _phone.html "$d/phone-390.png" 1632,1664
  host _palette.html "$d/palette.html?mode=light|900|1240" "$d/palette.html?mode=dark|900|1240"
  shot _palette.html "$d/palette.png" 1836,1264
done
rm -f _phone.html _palette.html
rm -rf "$PROFILE"
