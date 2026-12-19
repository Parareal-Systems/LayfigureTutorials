"""Simple clothes made from the figure itself: a shirt and a skirt that simulate as cloth.

(The "Make a simple shirt and skirt" tutorial walks through doing the same by hand.)

They need no content library and no licence: both are generated from the figure's own body
(its shape as it is now), skinned to its bones, and set up as cloth. They do not follow later
shape changes; make them again after reshaping.

Shirt: the body's own torso and upper arms (short sleeves), lifted off the skin, smoothed so it
bridges hollows like fabric instead of hugging every curve, and pushed back outside the body.
Skirt: rings around the hips from the waist down, each just outside the body's widest point at
that height (both legs inside), flaring out towards the hem.
"""
import math

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

from . import core

build, runtime = core.lazy("build"), core.lazy("runtime")

SHIRT_BONES = ("spine1", "spine2", "spine3", "spine4", "pectoral", "shoulder", "upperarm", "pelvis", "abdomen", "chest")
NOT_SHIRT = ("neck", "head", "forearm", "hand", "carpal", "thumb", "index", "mid", "ring", "pinky")
ARM_BONES = ("shoulder", "upperarm", "forearm", "hand", "carpal", "thumb", "index", "mid", "ring", "pinky")


def _group_share(body, words):
    """Per vertex: the share of its skin weight on bones whose names contain any of ``words``."""
    groups = {g.index: g.name.lower() for g in body.vertex_groups}
    n = len(body.data.vertices)
    hit, tot = np.zeros(n), np.zeros(n)
    for v in body.data.vertices:
        for g in v.groups:
            tot[v.index] += g.weight
            if any(k in groups.get(g.group, "") for k in words):
                hit[v.index] += g.weight
    return hit / np.maximum(tot, 1e-9)


def _rest_body(context, arm, body):
    """The body's vertices, normals and faces as it stands in its rest pose with its current shape
    (body object space), without subdivision."""
    _pose = core.mod("pose")
    held = _pose.capture(arm)
    off = [(m, m.show_viewport) for m in body.modifiers if m.type in ("SUBSURF", "COLLISION")
           or m.name.startswith("Layfigure ")]
    try:
        _pose.rest(arm)
        for m, _on in off:
            m.show_viewport = False
        context.view_layer.update()
        ev = body.evaluated_get(context.evaluated_depsgraph_get())
        me = ev.to_mesh()
        co = np.empty(len(me.vertices) * 3)
        me.vertices.foreach_get("co", co)
        nor = np.empty(len(me.vertices) * 3)
        me.vertices.foreach_get("normal", nor)
        faces = [tuple(p.vertices) for p in me.polygons]
        ev.to_mesh_clear()
    finally:
        for m, on in off:
            m.show_viewport = on
        _pose.restore(arm, held)
        context.view_layer.update()
    return co.reshape(-1, 3), nor.reshape(-1, 3), faces


def _bone_point(arm, body, name, tail=False):
    b = arm.data.bones.get(name)
    if b is None:
        return None
    p = arm.matrix_world @ (b.tail_local if tail else b.head_local)
    return body.matrix_world.inverted() @ p


def _material(name, colour, sheen=0.4):
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = (*colour, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.8
    for key in ("Sheen Weight", "Sheen"):
        if key in bsdf.inputs:
            bsdf.inputs[key].default_value = sheen
            break
    # a fine weave in the bumps, on the garment's own (undeformed) coordinates so it stays put
    coord = nt.nodes.new("ShaderNodeTexCoord")
    wave = nt.nodes.new("ShaderNodeTexNoise")
    wave.inputs["Scale"].default_value = 900.0
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.08
    nt.links.new(coord.outputs["Object"], wave.inputs["Vector"])
    nt.links.new(wave.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    nt.links.new(bsdf.outputs[0], out.inputs["Surface"])
    mat.diffuse_color = (*colour, 1.0)
    return mat


def _finish(context, arm, body, name, verts, faces, weights, colour, kind, pins=None):
    """Make the object, skin it, put it on the figure and switch cloth on."""
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], faces)
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    me.update()
    obj = bpy.data.objects.new(name, me)
    for col in body.users_collection:
        col.objects.link(obj)
    for bone, vw in weights.items():
        g = obj.vertex_groups.new(name=bone)
        for vi, w in vw:
            g.add([int(vi)], float(w), "REPLACE")
    me.materials.append(_material(f"{name} Fabric", colour))
    obj.layfigure_mesh.figure_path = body.layfigure_mesh.figure_path
    obj.layfigure_mesh.role = "FOLLOWER"
    obj.layfigure_mesh.label = name
    obj.layfigure_mesh.source = ""
    obj["layfigure_basic"] = kind
    build.bind(obj, arm)
    obj.matrix_parent_inverse = arm.matrix_world.inverted()
    obj.matrix_world = body.matrix_world
    context.view_layer.update()
    cloth = core.mod("cloth")
    context.scene.frame_set(context.scene.frame_start)
    cloth.setup(context, obj)
    if pins is not None:
        # these garments know where they are held (waistband, shoulders): set it directly
        g = obj.vertex_groups[cloth.PIN_GROUP]
        for i, w in enumerate(pins):
            g.add([i], float(1.0 if w > 0.97 else w), "REPLACE")
    return obj


def worn(arm, kind):
    return next((o for o in arm.children if o.get("layfigure_basic") == kind), None)


def remove_old(arm, kind):
    for o in list(arm.children):
        if o.get("layfigure_basic") == kind:
            cloth = core.mod("cloth")
            cloth.remove(o)
            bpy.data.objects.remove(o)


# -- skirt -----------------------------------------------------------------------------------------
def make_skirt(context, arm, length=0.6, flare=0.35, colour=(0.10, 0.18, 0.42), rings=16, around=72):
    """A skirt from the waist down: ``length`` 0 = very short, 1 = to the knee; ``flare`` how much it
    widens towards the hem (0 = straight)."""
    body = runtime.base_mesh(arm)
    if body is None:
        raise RuntimeError("select a figure first")
    remove_old(arm, "SKIRT")
    shirt = worn(arm, "SHIRT")
    # over a shirt (tucked in): the waistband sits outside it
    extra = float(shirt.get("layfigure_basic_ease", 0.012)) + 0.006 if shirt is not None else 0.0
    co, _nor, _faces = _rest_body(context, arm, body)
    co = co[_group_share(body, ARM_BONES) < 0.3]       # the hips and legs only, not hands hanging beside them
    waist = _bone_point(arm, body, "spine1") or Vector((0, 0, co[:, 2].max() * 0.6))
    knee = _bone_point(arm, body, "l_shin") or Vector((0, 0, co[:, 2].max() * 0.28))
    top = waist.z + 0.02
    hem = top - (0.25 + 0.75 * max(0.0, min(1.0, length))) * (top - knee.z)
    band = co[(co[:, 2] > top - 0.03) & (co[:, 2] < top + 0.03)]
    cx, cy = float(np.median(band[:, 0])) if len(band) else 0.0, float(np.median(band[:, 1])) if len(band) else 0.0
    angles = np.linspace(0.0, 2.0 * math.pi, around, endpoint=False)
    sector = 2.0 * math.pi / around * 1.6
    rel = co[:, :2] - np.array([cx, cy])
    rad = np.hypot(rel[:, 0], rel[:, 1])
    ang = np.arctan2(rel[:, 1], rel[:, 0])
    verts, prev = [], None
    for k in range(rings + 1):
        t = k / rings
        z = top + (hem - top) * t
        sel = np.abs(co[:, 2] - z) < 0.02
        r = np.zeros(around)
        for j, a in enumerate(angles):
            d = np.abs((ang[sel] - a + math.pi) % (2.0 * math.pi) - math.pi)
            near = rad[sel][d < sector]
            r[j] = near.max() if len(near) else 0.0
        if not r.any():
            r[:] = prev.max() if prev is not None else 0.15
        r = np.where(r <= 0, r[r > 0].min() if (r > 0).any() else 0.15, r)
        for _ in range(3):                                    # smooth around the ring
            r = 0.5 * r + 0.25 * (np.roll(r, 1) + np.roll(r, -1))
        r = r + (0.004 if k == 0 else 0.012) + extra          # snug at the waist, eased below
        if prev is not None:
            r = np.maximum(r, prev)                           # never narrower further down
        prev = r
        r = r + flare * 0.35 * (top - z)                      # A-line: wider towards the hem
        for j, a in enumerate(angles):
            verts.append((cx + r[j] * math.cos(a), cy + r[j] * math.sin(a), z))
    faces = []
    for k in range(rings):
        for j in range(around):
            a, b = k * around + j, k * around + (j + 1) % around
            faces.append((a, b, b + around, a + around))
    # skinned to the hips (the top), the rest follows the hips too: the cloth makes it swing
    n = len(verts)
    weights = {"pelvis": [(i, 1.0) for i in range(n)]}
    if arm.data.bones.get("spine1"):
        weights["spine1"] = [(i, 0.3) for i in range(around)]
    # held at the waistband (the top two rings), free below
    pins = [1.0 if i < 2 * around else 0.4 if i < 3 * around else 0.0 for i in range(n)]
    obj = _finish(context, arm, body, "Simple Skirt", verts, faces, weights, colour, "SKIRT", pins)
    obj["layfigure_basic_args"] = [length, flare, *colour]
    if shirt is not None:
        _hold_tucked(shirt)
    return obj


def _hold_tucked(shirt):
    """A shirt tucked into a skirt moves with the body (the skirt collides with it from outside: cloth.layer_order)."""
    cloth = core.mod("cloth")
    g = shirt.vertex_groups.get(cloth.PIN_GROUP)
    if g is not None:
        for i in range(len(shirt.data.vertices)):
            g.add([i], 1.0, "REPLACE")


# -- shirt -----------------------------------------------------------------------------------------
def make_shirt(context, arm, sleeve=0.45, ease=0.012, colour=(0.85, 0.83, 0.79)):
    """A short-sleeved shirt to the hips: ``sleeve`` how far down the upper arm (0..1), ``ease`` how
    far it stands off the skin (m)."""
    body = runtime.base_mesh(arm)
    if body is None:
        raise RuntimeError("select a figure first")
    remove_old(arm, "SHIRT")
    co, nor, faces = _rest_body(context, arm, body)
    n = len(co)
    groups = {g.index: g.name for g in body.vertex_groups}
    on = np.zeros(n)
    off = np.zeros(n)
    vw = {}
    for v in body.data.vertices:
        for g in v.groups:
            name = groups.get(g.group, "").lower()
            vw.setdefault(g.group, []).append((v.index, g.weight))
            if any(k in name for k in NOT_SHIRT):
                off[v.index] += g.weight
            elif any(k in name for k in SHIRT_BONES):
                on[v.index] += g.weight
    keep = off < 0.5
    # hem just above the hip joints (a hip-length tee); sleeves part way down the upper arm
    thigh = _bone_point(arm, body, "l_thigh")
    hem = (thigh.z + 0.03) if thigh is not None else float(np.percentile(co[:, 2], 52))
    keep &= co[:, 2] > hem
    neck = _bone_point(arm, body, "neck1")
    if neck is not None:
        keep &= co[:, 2] < neck.z
    upper_arm = _group_share(body, ("upperarm",)) > 0.3          # only the arm's own skin gets the sleeve cut
    for x in ("l", "r"):
        a, b = _bone_point(arm, body, f"{x}_upperarm"), _bone_point(arm, body, f"{x}_forearm")
        if a is None or b is None:
            continue
        axis = np.array(b - a)
        L = np.linalg.norm(axis)
        t = (co - np.array(a)) @ axis / max(L * L, 1e-9)
        side = (co[:, 0] > 0) if a.x > 0 else (co[:, 0] < 0)
        keep &= ~(side & upper_arm & (t > sleeve))
    chosen = [f for f in faces if all(keep[i] for i in f)]
    used = sorted({i for f in chosen for i in f})
    index = {old: new for new, old in enumerate(used)}
    faces2 = [tuple(index[i] for i in f) for f in chosen]
    p = co[used] + nor[used] * ease
    # smooth like fabric (bridges the hollows), then keep everything outside the skin
    edges = {(min(a, b), max(a, b)) for f in faces2 for a, b in zip(f, f[1:] + f[:1])}
    e = np.array(sorted(edges), dtype=np.int64)
    m = len(used)
    deg = np.bincount(e.ravel(), minlength=m).astype(float)
    # the edges (hem, neckline, sleeve ends) stay where they are cut: smoothing an open edge
    # would pull it in and up, shrinking the whole garment
    from collections import Counter
    edge_faces = Counter((min(a, b), max(a, b)) for f in faces2 for a, b in zip(f, f[1:] + f[:1]))
    rim = np.zeros(m, bool)
    for (a, b), k in edge_faces.items():
        if k == 1:
            rim[a] = rim[b] = True
    tri = [t for f in faces for t in ([f] if len(f) == 3 else [(f[0], f[1], f[2]), (f[0], f[2], f[3])])]
    tree = BVHTree.FromPolygons([tuple(c) for c in co], tri, all_triangles=True)
    for _round in range(4):
        for _ in range(6):
            acc = np.zeros_like(p)
            np.add.at(acc, e[:, 0], p[e[:, 1]])
            np.add.at(acc, e[:, 1], p[e[:, 0]])
            avg = acc / np.maximum(deg, 1)[:, None]
            p = np.where(rim[:, None], p, 0.5 * p + 0.5 * np.where(deg[:, None] > 0, avg, p))
        for i in range(m):
            loc, normal, _f, d = tree.find_nearest(Vector(p[i]))
            if loc is None:
                continue
            outside = (Vector(p[i]) - loc).dot(normal)
            if outside < ease * 0.7:
                p[i] = np.array(loc + normal * (ease * 0.7))
    weights = {}
    for gi, pairs in vw.items():
        mine = [(index[v], w) for v, w in pairs if v in index and w > 0.001]
        if mine:
            weights[groups[gi]] = mine
    # it moves with the body down to the waist; the last hand's width above the hem hangs free
    pins = np.clip((p[:, 2] - hem) / 0.12, 0.0, 1.0)
    obj = _finish(context, arm, body, "Simple Shirt", p, faces2, weights, colour, "SHIRT", list(pins))
    obj["layfigure_basic_ease"] = ease
    skirt = worn(arm, "SKIRT")
    if skirt is not None and skirt.get("layfigure_basic_args"):
        a = list(skirt["layfigure_basic_args"])           # made again, to sit outside the new shirt
        make_skirt(context, arm, a[0], a[1], tuple(a[2:5]))
    return obj
