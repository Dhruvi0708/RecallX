#!/bin/sh
set -eu

root=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
source_icon="$root/assets/recallx-icon.png"
iconset=$(mktemp -d "${TMPDIR:-/tmp}/recallx-iconset.XXXXXX")
trap 'rm -rf "$iconset"' EXIT

for size in 16 32 128 256 512; do
  sips -z "$size" "$size" "$source_icon" --out "$iconset/icon_${size}x${size}.png" >/dev/null
  doubled=$((size * 2))
  sips -z "$doubled" "$doubled" "$source_icon" --out "$iconset/icon_${size}x${size}@2x.png" >/dev/null
done

iconutil -c icns "$iconset" -o "$root/assets/recallx.icns"
echo "Created assets/recallx.icns"
