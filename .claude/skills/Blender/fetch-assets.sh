#!/bin/sh
# Fetch Poly Haven assets (all CC0) into assets/,
# each in its own folder, and check every file against its published MD5.
# Run on beast from ~/PROJECT. Needs curl and jq.
set -eu
agent=raymond-scene-build
root=assets
mkdir -p "$root"

# Each prints lines of "url md5 path" for one asset at one resolution.
model() {
  curl -fsS -A "$agent" "https://api.polyhaven.com/files/$1" | jq -r --arg a "$1" --arg r "$2" '
    .blend[$r].blend
      | "\(.url) \(.md5) \($a)/\($a).blend", (.include | to_entries[] | "\(.value.url) \(.value.md5) \($a)/\(.key)")'
}
sky() {
  curl -fsS -A "$agent" "https://api.polyhaven.com/files/$1" | jq -r --arg a "$1" --arg r "$2" '
    .hdri[$r].hdr | "\(.url) \(.md5) \($a)/\($a).hdr"'
}
texture() {
  curl -fsS -A "$agent" "https://api.polyhaven.com/files/$1" | jq -r --arg a "$1" --arg r "$2" '
    {diffuse: .Diffuse, rough: .Rough, normal: .nor_gl, height: .Displacement} | to_entries[]
      | "\(.value[$r].jpg.url) \(.value[$r].jpg.md5) \($a)/\(.key).jpg"'
}

{
  # Edit this list: model, texture or sky, then the asset's ID and resolution.
  model planter_pot_clay 2k
  texture weathered_brown_planks 4k
  sky garden_nook 2k
} >"$root/manifest.txt"

cut -d' ' -f3 "$root/manifest.txt" | while read -r path; do mkdir -p "$root/$(dirname "$path")"; done
# shellcheck disable=SC2016
xargs -P 8 -L 1 sh -c '[ -s "$0/$3" ] || curl -fsS -A raymond-scene-build -o "$0/$3" "$1"' "$root" <"$root/manifest.txt"
awk '{print $2 "  " $3}' "$root/manifest.txt" | (cd "$root" && md5sum -c --quiet -)
echo "assets ready: $(du -sh "$root" | cut -f1)"
