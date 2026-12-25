# Shared set-up for the Blender pictures: GPU, node building, meshes, camera, rendering.
import argparse
import math
import os
import subprocess
import sys
import time

import bpy
import numpy as np
from mathutils import Vector

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS = os.path.join(ROOT, "assets")
START = time.time()


def log(message):
    print(f"[{time.time() - START:6.1f}s] {message}", flush=True)


def arguments(shots):
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True)
    parser.add_argument("--shot", default=next(iter(shots)), choices=list(shots))
    parser.add_argument("--width", type=int, default=1200)
    parser.add_argument("--samples", type=int, default=96)
    parser.add_argument("--crop", type=float, nargs=4, metavar=("X0", "X1", "Y0", "Y1"))
    parser.add_argument("--tiles", type=int, nargs=2, metavar=("ACROSS", "DOWN"),
                        help="render in overlapping tiles: at 4K in one piece the GPU denoiser runs out of memory")
    parser.add_argument("--cpu", action="store_true", help="leave the graphics card alone")
    parser.add_argument("--fine", action="store_true", help="full geometry detail, for finals")
    return parser.parse_args(sys.argv[sys.argv.index("--") + 1:])


def start_blender(cpu=False):
    bpy.ops.wm.read_factory_settings(use_empty=True)  # first: it also resets the GPU choice
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "NONE" if cpu else "CUDA"  # OptiX kernels fail to compile on driver 550.163
    prefs.refresh_devices()
    for device in prefs.devices:
        device.use = device.type == ("CPU" if cpu else "CUDA")
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU" if cpu else "GPU"
    return scene


def link(obj):
    bpy.context.scene.collection.objects.link(obj)
    return obj


def mesh_object(name, verts, faces, mat, smooth=True):
    """Faces all have the same number of corners."""
    verts, faces = np.asarray(verts, np.float32), np.asarray(faces, np.int32)
    mesh = bpy.data.meshes.new(name)
    mesh.vertices.add(len(verts))
    mesh.vertices.foreach_set("co", verts.ravel())
    mesh.loops.add(faces.size)
    mesh.loops.foreach_set("vertex_index", faces.ravel())
    mesh.polygons.add(len(faces))
    mesh.polygons.foreach_set("loop_start", np.arange(0, faces.size, faces.shape[1], dtype=np.int32))
    mesh.update(calc_edges=True)
    mesh.polygons.foreach_set("use_smooth", np.full(len(faces), smooth))
    mesh.materials.append(mat)
    return link(bpy.data.objects.new(name, mesh))


def sheet_faces(rows, cols, wrap=False):
    """Quads over a (rows, cols) grid of vertices."""
    i, j = np.meshgrid(np.arange(rows - 1), np.arange(cols if wrap else cols - 1), indexing="ij")
    k = (j + 1) % cols
    return np.stack([i * cols + j, i * cols + k, (i + 1) * cols + k, (i + 1) * cols + j], -1).reshape(-1, 4)


class Nodes:
    """Small wrapper for building a node tree."""

    def __init__(self, name, tree=None):
        if tree is None:
            self.mat = bpy.data.materials.new(name)
            self.mat.use_nodes = True
            tree = self.mat.node_tree
            tree.nodes.clear()
            self.output = tree.nodes.new("ShaderNodeOutputMaterial")
        self.tree = tree

    def add(self, kind, inputs=None, **props):
        node = self.tree.nodes.new(kind)
        for key, value in props.items():
            setattr(node, key, value)
        for key, value in (inputs or {}).items():
            self.set(node.inputs[key], value)
        return node

    def set(self, socket, value):
        if isinstance(value, bpy.types.NodeSocket):
            self.tree.links.new(value, socket)
        else:
            socket.default_value = value

    def math(self, op, *values, clamp=False):
        node = self.add("ShaderNodeMath", operation=op, use_clamp=clamp)
        for socket, value in zip(node.inputs, values):
            self.set(socket, value)
        return node.outputs[0]

    def ramp(self, value, lo, hi, to_lo=0.0, to_hi=1.0):
        node = self.add("ShaderNodeMapRange", interpolation_type="SMOOTHSTEP")
        for key, v in zip(("Value", "From Min", "From Max", "To Min", "To Max"), (value, lo, hi, to_lo, to_hi)):
            self.set(node.inputs[key], v)
        return node.outputs[0]

    def mix(self, factor, c1, c2, blend="MIX"):
        node = self.add("ShaderNodeMix", data_type="RGBA", blend_type=blend)
        for socket, value in zip([s for s in node.inputs if s.enabled], (factor, c1, c2)):
            self.set(socket, value)
        return next(s for s in node.outputs if s.enabled)

    def noise(self, vector, scale, detail=4.0, rough=0.5):
        return self.add("ShaderNodeTexNoise", {"Vector": vector, "Scale": scale, "Detail": detail,
                                               "Roughness": rough}).outputs[0]

    def finish(self, surface=None, volume=None):
        if surface:
            self.set(self.output.inputs["Surface"], surface)
        if volume:
            self.set(self.output.inputs["Volume"], volume)
        return self.mat


def emitter(name, colour, strength):
    n = Nodes(name)
    return n.finish(n.add("ShaderNodeEmission", {"Color": (*colour, 1), "Strength": strength}).outputs[0])


def principled(name, **inputs):
    n = Nodes(name)
    return n.finish(n.add("ShaderNodeBsdfPrincipled", {k.replace("_", " "): v for k, v in inputs.items()}).outputs[0])


def sky(path, turn, strength, tint=(1, 1, 1), cap=None):
    """Light the scene with a panorama, turned by `turn` radians about the vertical."""
    world = bpy.data.worlds.new("Sky")
    bpy.context.scene.world = world
    world.use_nodes = True
    world.node_tree.nodes.clear()
    n = Nodes("Sky", world.node_tree)
    where = n.add("ShaderNodeMapping", {"Vector": n.add("ShaderNodeTexCoord").outputs["Generated"], "Rotation": (0, 0, turn)})
    colour = n.add("ShaderNodeTexEnvironment", {"Vector": where.outputs[0]},
                   image=bpy.data.images.load(os.path.join(ASSETS, path))).outputs[0]
    if cap:
        colour = n.mix(1.0, colour, (*cap, 1), "DARKEN")
    colour = n.mix(1.0, colour, (*tint, 1), "MULTIPLY")
    back = n.add("ShaderNodeBackground", {"Color": colour, "Strength": strength})
    n.set(n.add("ShaderNodeOutputWorld").inputs[0], back.outputs[0])
    return n


def area_light(name, location, target, size, power, colour=(1, 1, 1), **ray_visibility):
    lamp = bpy.data.lights.new(name, "AREA")
    lamp.shape, lamp.size, lamp.size_y = "RECTANGLE", *size
    lamp.energy, lamp.color = power, colour
    obj = link(bpy.data.objects.new(name, lamp))
    obj.location = location
    obj.rotation_euler = (Vector(target) - Vector(location)).to_track_quat("-Z", "Y").to_euler()
    for key, value in ray_visibility.items():
        setattr(obj, f"visible_{key}", value)
    return obj


def camera(location, target, lens, fstop, focus, unit=1.0, roll=0.0):
    """`unit` is the length of one Blender unit in metres, so f-stops blur as real ones do."""
    cam = bpy.data.cameras.new("Camera")
    cam.lens, cam.clip_start, cam.clip_end = lens, 0.01, 10000
    obj = link(bpy.data.objects.new("Camera", cam))
    view = (Vector(target) - Vector(location)).normalized()
    quat = view.to_track_quat("-Z", "Y")
    obj.location, obj.rotation_euler = location, quat.to_euler()
    obj.rotation_euler.rotate_axis("Z", math.radians(roll))
    cam.dof.use_dof = fstop is not None
    if fstop:
        cam.dof.focus_distance = (Vector(focus) - Vector(location)).dot(view)
        cam.dof.aperture_fstop = fstop * unit
        cam.dof.aperture_blades = 9
    bpy.context.scene.camera = obj
    return obj


def render(args, aspect, look="AgX - Medium High Contrast", exposure=0.0, bounces=24, clamp=10, threshold=0.01):
    scene = bpy.context.scene
    r, c = scene.render, scene.cycles
    r.resolution_x, r.resolution_y = args.width, args.width * aspect[1] // aspect[0]
    c.samples, c.use_adaptive_sampling, c.adaptive_threshold = args.samples, True, threshold
    c.max_bounces = c.transmission_bounces = c.transparent_max_bounces = bounces
    c.diffuse_bounces, c.glossy_bounces, c.volume_bounces = 4, bounces, 2
    c.blur_glossy, c.sample_clamp_indirect = 0.3, clamp
    c.use_denoising, c.denoiser, c.denoising_use_gpu = True, "OPENIMAGEDENOISE", c.device == "GPU"
    c.denoising_input_passes, c.denoising_prefilter = "RGB_ALBEDO_NORMAL", "ACCURATE"
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = look
    scene.view_settings.exposure = exposure
    r.image_settings.file_format, r.image_settings.color_depth = "PNG", "16"
    if args.crop:
        r.use_border = r.use_crop_to_border = True
        r.border_min_x, r.border_max_x, r.border_min_y, r.border_max_y = args.crop
    if args.tiles:
        return render_tiles(args, r)
    r.filepath = os.path.join(ROOT, args.out)
    log("rendering")
    bpy.ops.render.render(write_still=True)
    log(f"saved {args.out}")


def render_tiles(args, r, margin=48):
    """Render piece by piece, each with a margin that is cut off again, and join them."""
    width, height, (across, down) = r.resolution_x, r.resolution_y, args.tiles
    final = os.path.join(ROOT, args.out)
    r.use_border = r.use_crop_to_border = True
    r.use_persistent_data = True
    names = []
    for row in range(down):
        for col in range(across):
            x0, x1 = width * col // across, width * (col + 1) // across
            y0, y1 = height * row // down, height * (row + 1) // down
            a, b, c, d = max(x0 - margin, 0), min(x1 + margin, width), max(y0 - margin, 0), min(y1 + margin, height)
            r.border_min_x, r.border_max_x = a / width, b / width
            r.border_min_y, r.border_max_y = 1 - d / height, 1 - c / height
            name = final.replace(".png", f"-tile{row}{col}.png")
            r.filepath = name
            bpy.ops.render.render(write_still=True)
            subprocess.run(["magick", name, "-crop", f"{x1 - x0}x{y1 - y0}+{x0 - a}+{y0 - c}", "+repage", name], check=True)
            names.append(name)
            log(f"tile {len(names)} of {across * down}")
    subprocess.run(["magick", "montage", *names, "-tile", f"{across}x{down}", "-geometry", "+0+0", "-depth", "16", final], check=True)
    for name in names:
        os.remove(name)
    log(f"saved {args.out}")


# ---- Liquid as a distance field --------------------------------------------------------
class Field:
    """A solid described by its signed distance on a grid (negative inside), built up from
    parts that melt together, then turned into a mesh."""

    def __init__(self, lo, hi, step):
        self.lo, self.step = np.array(lo, float), step
        self.shape = tuple(int(math.ceil((b - a) / step)) + 1 for a, b in zip(lo, hi))
        self.d = np.full(self.shape, 1.0, np.float32)

    def box(self, lo, hi):
        """The slice of the grid covering a region, and its x, y, z coordinates."""
        a = np.clip(np.floor((np.array(lo) - self.lo) / self.step).astype(int), 0, self.shape)
        b = np.clip(np.ceil((np.array(hi) - self.lo) / self.step).astype(int) + 1, 0, self.shape)
        axes = [(self.lo[i] + self.step * np.arange(a[i], b[i])).astype(np.float32) for i in range(3)]
        return tuple(slice(p, q) for p, q in zip(a, b)), np.meshgrid(*axes, indexing="ij", sparse=True)

    def melt(self, where, part, k):
        """Join a part on, with a fillet about k wide, as surface tension would."""
        old = self.d[where]
        h = np.maximum(k - np.abs(old - part), 0) / k
        self.d[where] = np.minimum(old, part) - h * h * k / 4

    def tube(self, points, radii, k):
        """A string of beads joined into a smooth, tapering jet."""
        points, radii = np.asarray(points, float), np.asarray(radii, float)
        pad = radii.max() + 2 * k + 2 * self.step
        where, (x, y, z) = self.box(points.min(0) - pad, points.max(0) + pad)
        best = None
        for p, q, a, b in zip(points[:-1], points[1:], radii[:-1], radii[1:]):
            v = q - p
            t = np.clip(((x - p[0]) * v[0] + (y - p[1]) * v[1] + (z - p[2]) * v[2]) / max(v @ v, 1e-9), 0, 1)
            d = np.sqrt((x - p[0] - t * v[0]) ** 2 + (y - p[1] - t * v[1]) ** 2 + (z - p[2] - t * v[2]) ** 2) - (a + (b - a) * t)
            best = d if best is None else np.minimum(best, d)
        self.melt(where, best, k)

    def bead(self, centre, radius, stretch=1.0, k=0.02):
        where, (x, y, z) = self.box(np.array(centre) - radius * 1.6 - 2 * k, np.array(centre) + radius * 1.6 + 2 * k)
        d = np.sqrt((x - centre[0]) ** 2 + (y - centre[1]) ** 2 + ((z - centre[2]) / stretch) ** 2) - radius
        self.melt(where, d * min(1, stretch), k)

    def mesh(self, name, mat):
        import openvdb as vdb
        d = self.d
        for axis in range(3):  # close the solid at the edges of the grid
            for end in (0, -1):
                np.moveaxis(d, axis, 0)[end] = np.maximum(np.moveaxis(d, axis, 0)[end], self.step)
        grid = vdb.FloatGrid(self.step * 4)
        grid.copyFromArray(np.clip(d, -self.step * 4, self.step * 4))
        points, tris, quads = grid.convertToPolygons(isovalue=0.0, adaptivity=0.0)
        obj = mesh_object(name, points * self.step + self.lo, quads[:, ::-1], mat)
        p = points[quads] * self.step
        volume = np.einsum("ij,ij->i", p[:, 0], np.cross(p[:, 1], p[:, 2]) + np.cross(p[:, 2], p[:, 3])).sum() / 6
        if volume > 0:  # quads were reversed above; put them back if that turned it inside out
            obj.data.flip_normals()
        log(f"{name}: {len(quads)} faces, volume {abs(volume):.1f}, flipped {volume > 0}")
        return obj
