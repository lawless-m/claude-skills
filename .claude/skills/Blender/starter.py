# Smallest complete scene: a glass and a brass ball on a floor, under a soft light.
# Run it from the dev host:  sh scripts/blend.sh starter first --width 960 --samples 64
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *  # noqa: E402,F403

SHOTS = {  # the first is the default
    "main": dict(camera=(0, -7, 2.2), target=(0, 0, 0.8), lens=50, fstop=4, focus=(0, -1, 1), aspect=(16, 9)),
    "low": dict(camera=(-4, -5, 0.7), target=(0, 0, 0.9), lens=40, fstop=4, focus=(0, -1, 1), aspect=(16, 9)),
}
args = arguments(SHOTS)
shot = SHOTS[args.shot]
start_blender(cpu=args.cpu)


def ball(name, x, mat):
    rows, cols = (200, 400) if args.fine else (60, 120)
    up, around = np.linspace(0, math.pi, rows)[:, None], np.linspace(0, 2 * math.pi, cols, endpoint=False)[None]
    points = np.stack([np.sin(up) * np.cos(around), np.sin(up) * np.sin(around), -np.cos(up) * np.ones((1, cols))], -1)
    mesh_object(name, points.reshape(-1, 3) + (x, 0, 1), sheet_faces(rows, cols, wrap=True), mat)


ball("Glass", -1.1, principled("Glass", Base_Color=(1, 1, 1, 1), Roughness=0.0, IOR=1.5, Transmission_Weight=1.0))
ball("Brass", 1.1, principled("Brass", Base_Color=(0.8, 0.55, 0.2, 1), Metallic=1.0, Roughness=0.15))
mesh_object("Floor", [(-30, -30, 0), (30, -30, 0), (30, 30, 0), (-30, 30, 0)], [(0, 1, 2, 3)],
            principled("Floor", Base_Color=(0.25, 0.22, 0.2, 1), Roughness=0.35), smooth=False)
area_light("Key", (-5, 3, 6), (0, 0, 1), (2, 2), 1200, (1.0, 0.9, 0.8))
area_light("Fill", (6, -4, 4), (0, 0, 1), (4, 4), 250, (0.7, 0.85, 1.0))

camera(shot["camera"], shot["target"], shot["lens"], shot["fstop"], shot["focus"])
render(args, shot["aspect"])
