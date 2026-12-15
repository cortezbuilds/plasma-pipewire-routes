#!/usr/bin/env bash
# Run as a normal user in a clean Arch checkout with build dependencies installed.
set -euo pipefail
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT

make verify
cp dist/plasma-pipewire-routes.plasmoid "$tmp/original"
make arch
cmp "$tmp/original" dist/plasma-pipewire-routes.plasmoid

# Check the actual installed payload of the package, including every QML file.
mkdir "$tmp/portable" "$tmp/system"
bsdtar -xf "$tmp/original" -C "$tmp/portable"
bsdtar -xf dist/*.pkg.tar.zst -C "$tmp/system"
diff -r "$tmp/portable" "$tmp/system/usr/share/plasma/plasmoids/com.cortezbuilds.hdmihealth"
cmp LICENSE "$tmp/system/usr/share/licenses/plasma-pipewire-routes/LICENSE"
cd dist
sha256sum ./*.plasmoid ./*.pkg.tar.zst > SHA256SUMS
sha256sum -c SHA256SUMS
