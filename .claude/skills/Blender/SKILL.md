---
name: Blender
description: Use when asked to make, render or change a 3D picture, scene or realistic image with Blender or Cycles - "render me a...", "make a picture of...", "use Blender", "use the 3090 to render", photoreal stills, product shots, splashes, fur, glass, water - or when a Blender render on beast is slow, black, noisy or out of memory. Covers the headless Blender install on beast, running scenes as Python scripts from the dev host, free Poly Haven assets, 4K finals and the known faults.
---

# Blender on beast

Blender 5.2.6 LTS is on beast in `~/blender/current/blender`, run headless over SSH. There is no
window: a scene is a Python script (`bpy` + numpy) kept in the project's repo. Beast is Debian 13 with
an RTX 3090 and 40 threads, and is Matthew's alone.

Worked examples, with write-ups: the Raymond repo, `blender/*.py`, `docs/cloche.md` and
`docs/blender-pictures.md`. Raymond is `C:\Sprout\Raymond` on the dev host.

## Start a project

Copy these from this folder:

| File | To | What it does |
|---|---|---|
| `common.py` | `blender/` | GPU set-up, node and mesh helpers, sky, camera, rendering, tiles, liquid as a distance field |
| `starter.py` | `blender/NAME.py` | Smallest complete scene; edit it |
| `blend.sh` | `scripts/` | Copies `blender/` to `~/PROJECT` on beast, renders, fetches the image |
| `fetch-assets.sh` | `blender/` | Poly Haven downloads, MD5-checked; edit the list, run on beast from `~/PROJECT` |
| `install-blender.sh` | - | Only if Blender is missing. No sudo |

```sh
sh scripts/blend.sh NAME study1 --width 1200 --samples 64             # about 10 to 60 seconds
sh scripts/blend.sh NAME check --width 3840 --samples 128 --fine --crop 0.4 0.6 0.4 0.6
```

`--crop` is X0 X1 Y0 Y1 as fractions from the bottom left. `--shot` picks a framing from the scene's
`SHOTS`. `--cpu` leaves the graphics card alone. `--fine` sets `args.fine`, for the scene to act on.

Git-ignore `out/`, `assets/` and `tmp/`. In a Sprout room people cannot open ignored files, so put
anything they should see in `docs/`.

## Finals

Run in tmux on beast, in tiles:

```sh
tmux new-session -d -s final "cd ~/PROJECT && nice ~/blender/current/blender -b --factory-startup \
  --python-exit-code 1 -P blender/NAME.py -- --out out/final.png --width 3840 --samples 512 --fine --tiles 3 2 > out/final.log 2>&1"
```

A 4K final takes roughly 2 to 10 minutes. **Success is not proof of a picture:** after a GPU error
Blender can still save a black image. Search the log for ` ERROR `, then open the image, and full-size
crops of it.

## Limits of the machine

- **CUDA, not OptiX.** The NVIDIA driver (550.163) is too old for Blender 5.2's OptiX shaders, although
  `libnvoptix1` is installed. The error is "missing implementation for PTX intrinsic". Recheck if the driver changes.
- **About 6 GB of GPU memory is free.** `llama-server` (systemd, Gemma for Mallard) holds 17 of the
  24 GB. Leave it running. Stopping it needs Matthew's agreement, and systemd restarts it.
- **One GPU render at a time.** Two together overflow the memory: a 30-second study took ten minutes.
- **The denoiser crashes on a whole 4K frame.** Hence `--tiles`.
- **Setting `cycles.device = "CPU"` is not enough** to keep off the GPU; the compute device must be
  `NONE` too. `start_blender(cpu=True)` does both.
- `read_factory_settings` also resets the GPU choice, so it must come first.
- Ask before `sudo`. Blender itself needs none.

## Assets

Poly Haven is CC0. List: `https://api.polyhaven.com/assets?t=models|hdris|textures`; files and MD5s:
`https://api.polyhaven.com/files/ID`; thumbnail: `https://cdn.polyhaven.com/asset_img/thumbs/ID.png?width=300`.
Send a User-Agent. It is good for plants, props, wood and skies, and has no useful animals.

## Getting a good picture

What Matthew sent back, and what fixed it:

- **Settle the composition first**, with several quick framings, before polishing. One hero; no line-up
  of objects seen from above.
- **Ask for a reference photo early**, and measure against it. It helped more than any setting. Keep
  supplied photos out of the repo.
- **Model the thing itself.** A wave is the sea rising, not an object on the water.
- **Creatures: get the anatomy right bald**, then add fur. Blend hair length and direction between bones,
  or a seam shows.
- **Check at full detail.** Seams, cuffs and gravel-like foam did not show in previews.
- **When a fault survives two fixes, measure the geometry** instead of guessing from renders.

## Faults that cost time

| Symptom | Cause |
|---|---|
| Water has no reflections, light is black | Faces point inwards. Outward normals go into the air |
| Drops darken instead of focusing light | Mesh is not closed. Check its volume |
| Sea in front of spray turns milky | Spray is mirrored whole: set `visible_glossy = False` on it |
| Caustics missing or noisy | Path tracing finds them badly. `cloche.py` in Raymond photon-maps them |
| `import numpy` fails oddly | A scratch script is named after a Python module, such as `inspect.py` |
| `pkill -f NAME` over SSH kills your own session | It matches its own command line: use `pkill -x blender` |
