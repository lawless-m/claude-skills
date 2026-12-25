#!/bin/sh
# From the dev host: copy blender/ to beast, render one picture there, and fetch it.
#   scripts/blend.sh SCENE NAME [OPTIONS...]    e.g. scripts/blend.sh starter first --width 960
# Runs blender/SCENE.py in ~/PROJECT on beast, where PROJECT is this folder's name.
# Writes out/NAME.png here, and out/NAME.png and out/NAME.log there.
set -eu
cd "$(dirname "$0")/.."
project=$(basename "$PWD")
scene=$1
name=$2
shift 2
ssh_opts="-o BatchMode=yes -o ClearAllForwardings=yes"
# shellcheck disable=SC2086,SC2029
ssh $ssh_opts beast "mkdir -p ~/$project/blender ~/$project/out"
# shellcheck disable=SC2086
scp -q $ssh_opts blender/* "beast:$project/blender/"
# shellcheck disable=SC2086,SC2029
ssh $ssh_opts beast "cd ~/$project && rm -f out/$name.png && nice ~/blender/current/blender -b --factory-startup \
  --python-exit-code 1 -P blender/$scene.py -- --out out/$name.png $* >out/$name.log 2>&1; status=\$?; \
  grep -E '^\[|Error| ERROR |line [0-9]+' out/$name.log | tail -20; exit \$status"
mkdir -p out
# shellcheck disable=SC2086
scp -q $ssh_opts "beast:$project/out/$name.png" out/
