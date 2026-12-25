#!/bin/sh
# Install the pinned Blender release into ~/blender on beast. No sudo: it is a
# self-contained tarball. The published SHA-256 is checked before unpacking.
set -eu
version=5.2.6
name=blender-$version-linux-x64
url=https://download.blender.org/release/Blender${version%.*}
mkdir -p "$HOME/blender"
cd "$HOME/blender"
if [ ! -x "$name/blender" ]; then
  curl -fsSO "$url/$name.tar.xz"
  curl -fsS "$url/blender-$version.sha256" | grep " $name.tar.xz\$" | sha256sum -c -
  tar xf "$name.tar.xz"
  rm "$name.tar.xz"
fi
ln -sfn "$name" current
"$HOME/blender/current/blender" --version | head -1
