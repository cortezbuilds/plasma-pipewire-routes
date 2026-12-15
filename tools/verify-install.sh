#!/usr/bin/env bash
# Install and remove the archive entirely inside a disposable user profile.
set -euo pipefail

tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
export HOME="$tmp" XDG_DATA_HOME="$tmp/data" XDG_CONFIG_HOME="$tmp/config" XDG_CACHE_HOME="$tmp/cache"
export QT_QPA_PLATFORM=offscreen
id=com.cortezbuilds.hdmihealth
root="$XDG_DATA_HOME/plasma/plasmoids"
mkdir -p "$root"
kpackage=(kpackagetool6 -t Plasma/Applet -p "$root")
"${kpackage[@]}" -i "$1"
"${kpackage[@]}" -s "$id"
python3 -Im zipfile -e "$1" "$tmp/expected"
diff -r "$tmp/expected" "$root/$id"
"${kpackage[@]}" -r "$id"
test ! -e "$root/$id"
