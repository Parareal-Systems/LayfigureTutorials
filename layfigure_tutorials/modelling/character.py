"""Pip, the character of the character tutorials: its sizes, its body, its bones, and how it is bound.

One character runs through the whole group, so each tutorial builds on what the others make:
- char_body models Pip (a box, mirrored, extruded into legs, arms and a head, with Subdivision Surface);
- char_rig builds the bones ("Pip Rig"); char_skin binds the body to them;
- char_pose adds IK and poses; char_props binds a hat, a cup and a scarf to it;
- char_sculpt sculpts a detailed copy ("Pip Sculpt"); char_paint unwraps, paints and bakes its detail onto Pip;
- char_cloth makes a dress from Pip's body and simulates it as cloth, Pip being what it collides with.

Each page still works on its own: what it needs from another tutorial is built here when it is missing
(body(), rig(), bound()). Pip is about 1.2 m tall, stands on the floor at the origin, faces the front view (-Y),
arms straight out to the sides (a T-pose, the easiest pose to rig). Its left side is +X, so its left bones end
in .L, as Blender's mirroring tools expect.

The body is one object, "Pip", built from layers kept on it as custom properties, so one tutorial's Do It for Me
does not undo another's: pip_stage (char_body's page), pip_bound (char_skin's page, 0 = not bound),
pip_surface (char_paint's page, 0 = not painted) and pip_collide (char_cloth's: 1 = a Collision modifier, so cloth
rests on Pip). Binding, painting and collision need the finished body: on the body's earlier pages they are dropped.
"""
import contextlib
import math

import bmesh
import bpy
from mathutils import Vector

from . import kit

COLL = "Character"
BODY = "Pip"
RIG = "Pip Rig"
EYES = ("Pip Eye.L", "Pip Eye.R")
HEIGHT = 1.2                    # floor to the top of the head, about

# -- the body ------------------------------------------------------------------------------------------------------
# The torso: a box 0.34 m wide, 0.24 m deep, from 0.40 to 0.76 m up, cut into a grid (6 x 2 x 4 faces) so legs,
# arms and the neck can be pulled out of its faces. Only the +X half is modelled; a Mirror modifier makes the rest.
W, D = 0.18, 0.13               # half width, half depth
Z0, Z1 = 0.40, 0.78             # bottom and top
XS = [W * i / 3 for i in range(-3, 4)]          # -0.18 .. 0.18: 5 loop cuts across
YS = [-D, 0.0, D]                               # 1 loop cut front to back
ZS = [Z0 + (Z1 - Z0) * i / 4 for i in range(5)]  # 3 loop cuts around

# Each limb: (rings from the body outwards), a ring being (where along the limb, (half size, half size)).
LEG_X = XS[5]                   # the legs come out of the outer 2 x 2 faces under the torso
LEG = [(0.36, (0.078, 0.084)), (0.27, (0.070, 0.072)), (0.235, (0.067, 0.068)), (0.20, (0.066, 0.066)),
       (0.10, (0.058, 0.060)), (-0.005, (0.066, 0.074))]             # z of each ring, (x, y) half sizes
TOE = 0.18                      # the feet reach this far forward (-Y)
ARM_Z = (ZS[2] + ZS[4]) / 2     # the arms come out of the top 2 x 2 faces of the side
ARM = [(0.225, (0.080, 0.075)), (0.31, (0.062, 0.060)), (0.34, (0.058, 0.056)), (0.43, (0.050, 0.048)),
       (0.46, (0.064, 0.034)), (0.535, (0.054, 0.028))]             # x of each ring, (y, z) half sizes
NECK_Y = -0.005
HEAD = [(0.82, (0.062, 0.060)), (0.86, (0.135, 0.125)), (0.93, (0.200, 0.180)), (1.04, (0.215, 0.190)),
        (1.13, (0.185, 0.165)), (1.19, (0.110, 0.100))]            # z of each ring, (x, y) half sizes
ROUND = 0.72                    # a ring's corners pulled in, so it is round after Subdivision

# The body tutorial's pages, and what each adds (char_body's page numbers).
BOX, HALF, SMOOTH, LEGS, FEET, ARMS, HANDS, HEADS, SHAPE, EYE, FINAL = 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12
SKIN = (0.88, 0.50, 0.33)       # Pip's colour (linear)


def collection():
    return kit.collection(COLL)


def _grid_box(bm):
    """The torso's half box: the surface of the grid for x >= 0, open on the mirror plane x = 0."""
    xs = [x for x in XS if x >= -1e-9]
    vs = {}

    def v(i, j, k):
        key = (i, j, k)
        if key not in vs:
            vs[key] = bm.verts.new((xs[i], YS[j], ZS[k]))
        return vs[key]
    ni, nj, nk = len(xs) - 1, len(YS) - 1, len(ZS) - 1
    quads = []
    for i in range(ni):                          # bottom and top
        for j in range(nj):
            quads.append(((v(i, j, 0), v(i, j + 1, 0), v(i + 1, j + 1, 0), v(i + 1, j, 0)), (0, 0, -1)))
            quads.append(((v(i, j, nk), v(i + 1, j, nk), v(i + 1, j + 1, nk), v(i, j + 1, nk)), (0, 0, 1)))
    for i in range(ni):                          # front and back
        for k in range(nk):
            quads.append(((v(i, 0, k), v(i + 1, 0, k), v(i + 1, 0, k + 1), v(i, 0, k + 1)), (0, -1, 0)))
            quads.append(((v(i, nj, k), v(i, nj, k + 1), v(i + 1, nj, k + 1), v(i + 1, nj, k)), (0, 1, 0)))
    for j in range(nj):                          # the outer side
        for k in range(nk):
            quads.append(((v(ni, j, k), v(ni, j + 1, k), v(ni, j + 1, k + 1), v(ni, j, k + 1)), (1, 0, 0)))
    for corners, out in quads:
        f = bm.faces.new(corners)
        f.normal_update()
        if f.normal.dot(Vector(out)) < 0:
            f.normal_flip()
    return bm


def _faces(bm, test):
    bm.normal_update()
    return [f for f in bm.faces if test(f.calc_center_median(), f.normal)]


def _snap(n):
    return 0.0 if abs(n) < 0.5 else math.copysign(1.0, n)


def _extrude(bm, cap, centre, half, axes, to, size, mirror_plane=False):
    """Pull the faces `cap` out to a new ring: the ring around `centre` (half sizes `half` along `axes`) goes to
    `to` with half sizes `size`, corners rounded. Returns the new cap faces and the new side faces."""
    r = bmesh.ops.extrude_face_region(bm, geom=cap)
    new_faces = [e for e in r["geom"] if isinstance(e, bmesh.types.BMFace)]
    new_verts = [e for e in r["geom"] if isinstance(e, bmesh.types.BMVert)]
    bmesh.ops.delete(bm, geom=cap, context="FACES")
    a1, a2 = axes
    for vert in new_verts:
        d = vert.co - centre
        n1, n2 = _snap(d.dot(a1) / half[0]), _snap(d.dot(a2) / half[1])
        k = ROUND if n1 and n2 else 1.0
        vert.co = to + a1 * (n1 * size[0] * k) + a2 * (n2 * size[1] * k)
    sides = [f for f in {f for vert in new_verts for f in vert.link_faces} if f not in new_faces]
    for f in sides + new_faces:
        f.normal_update()
    if mirror_plane:                             # (what Mirror's Clipping does by hand: no wall on the mirror)
        wall = [f for f in sides if all(abs(vert.co.x) < 1e-6 for vert in f.verts)]
        bmesh.ops.delete(bm, geom=wall, context="FACES")
        sides = [f for f in sides if f not in wall]
    return new_faces, sides


def _limb(bm, cap, start, start_half, axes, rings, along, mirror_plane=False):
    """Extrude `cap` ring after ring; `along(t)` gives the centre of the ring at position t."""
    centre, half, sides = start, start_half, []
    for t, size in rings:
        to = along(t)
        cap, sides = _extrude(bm, cap, centre, half, axes, to, size, mirror_plane)
        centre, half = to, size
    return cap, sides, centre, half


def cage(stage=FINAL):
    """Pip's body as a bmesh, as it is at the end of the body tutorial's page `stage`: the +X half until the Mirror
    is applied on the last page, then the whole of it."""
    X, Y, Z = Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))
    bm = bmesh.new()
    _grid_box(bm)
    if stage < HALF:                             # (the whole box first, as you make it by hand)
        bmesh.ops.mirror(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], axis="X", merge_dist=1e-5)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        return _in_order(bm)
    if stage >= LEGS:
        cap = _faces(bm, lambda c, n: n.z < -0.9 and c.x > XS[4] - 1e-6)
        rings = LEG if stage >= FEET else LEG[:-1]
        cap, sides, _c, _h = _limb(bm, cap, Vector((LEG_X, 0, Z0)), (W / 3, D), (X, Y), rings,
                                   lambda z: Vector((LEG_X, -0.01 if z < 0.05 else 0.0, z)))
        if stage >= FEET:                        # the front of the last segment, pulled forward into a foot
            front = [f for f in sides if f.normal.y < -0.7]
            r = bmesh.ops.extrude_face_region(bm, geom=front)
            toe = [e for e in r["geom"] if isinstance(e, bmesh.types.BMVert)]
            bmesh.ops.delete(bm, geom=front, context="FACES")
            y_front = min(v.co.y for v in toe)
            for v in toe:
                v.co.y = y_front - (TOE - 0.066)
                v.co.z = -0.005 + (v.co.z + 0.005) * 0.7
                v.co.x = LEG_X + (v.co.x - LEG_X) * 0.9
    if stage >= ARMS:
        cap = _faces(bm, lambda c, n: n.x > 0.9 and c.z > ZS[2] + 1e-6 and c.x > W - 1e-6)
        rings = ARM if stage >= HANDS else ARM[:4]
        _limb(bm, cap, Vector((W, 0, ARM_Z)), (D, (ZS[4] - ZS[2]) / 2), (Y, Z), rings,
              lambda x: Vector((x, 0.0, ARM_Z)))
    if stage >= HEADS:
        cap = _faces(bm, lambda c, n: n.z > 0.9 and c.x < XS[4] - 1e-6 and c.z > Z1 - 1e-6)
        cap, _s, top, _h = _limb(bm, cap, Vector((0, 0, Z1)), (W / 3, D), (X, Y), HEAD,
                                 lambda z: Vector((0, NECK_Y, z)), mirror_plane=True)
        crown = [v for f in cap for v in f.verts if abs(v.co.x) < 1e-6 and abs(v.co.y - NECK_Y) < 1e-6]
        for v in crown:                          # the middle of the top, lifted: a round head
            v.co.z += 0.03
    if stage >= SHAPE:
        _shape(bm)
    if stage >= FINAL:                           # the Mirror applied: the whole body, joined down the middle
        bmesh.ops.mirror(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], axis="X", merge_dist=1e-4)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return _in_order(bm)


def _in_order(bm):
    """Vertices, edges and faces sorted by where they are: bmesh's operators order new elements by memory
    address, so without this Pip's vertex numbers would change from one build to the next."""
    def at(co):
        return round(co.z, 5), round(co.x, 5), round(co.y, 5)

    def sort(seq, key):                          # (BMesh sorts by a number: the rank in a Python sort)
        rank = {e: i for i, e in enumerate(sorted(seq, key=key))}
        seq.sort(key=lambda e: rank[e])
        seq.index_update()
    sort(bm.verts, lambda v: at(v.co))
    sort(bm.edges, lambda e: tuple(sorted(v.index for v in e.verts)))
    sort(bm.faces, lambda f: (at(f.calc_center_median()), tuple(sorted(v.index for v in f.verts))))
    return bm


def _shape(bm):
    """The torso tapered to the shoulders and rounded at the belly, as with Proportional Editing (O)."""
    rows = {round(z, 4): s for z, s in zip(ZS, ((1.0, 1.0), (1.04, 1.06), (1.0, 1.02), (0.94, 0.96), (0.84, 0.9)))}
    for v in bm.verts:
        s = rows.get(round(v.co.z, 4))
        if s is not None and abs(v.co.x) <= W + 1e-6:
            v.co.x *= s[0]
            v.co.y *= s[1]


def _mods(o, stage):
    if HALF <= stage < FINAL:
        kit.mod(o, "MIRROR", use_clip=True, use_mirror_merge=True, merge_threshold=0.001)
    if stage >= SMOOTH:
        kit.mod(o, "SUBSURF", "Subdivision", levels=2, render_levels=2)


def _eyes(body):
    """Two flattened black spheres on the face, found by casting a ray at the smoothed head."""
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    out = []
    for name, side in zip(EYES, (1, -1)):
        hit, at, normal, _i = body.ray_cast(Vector((0.075 * side, -1.0, 1.02)), Vector((0, 1, 0)), depsgraph=dg)
        at = at if hit else Vector((0.075 * side, -0.17, 1.02))

        def build(name=name, at=at):
            bm = bmesh.new()
            bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=8, radius=0.032)
            o = kit.mesh_object(name, bm, collection(), location=body.matrix_world @ (at + Vector((0, 0.012, 0))),
                                smooth=True)
            o.scale = (1.0, 0.55, 1.15)
            return kit.paint(o, "Black")
        o = kit.put(name, build)
        o.parent = body
        o.matrix_parent_inverse = body.matrix_world.inverted()
        out.append(o)
    return out


# -- the layers on Pip -----------------------------------------------------------------------------------------------
LAYERS = {"stage": FINAL, "bound": 0, "surface": 0, "collide": 0}


def layers(o=None):
    """The layers our Pip in the scene has now (defaults when there is none of ours)."""
    o = o if o is not None else bpy.data.objects.get(BODY)
    return {k: (int(o.get("pip_" + k, d)) if kit.mine(o) else d) for k, d in LAYERS.items()}


def pip(**changes):
    """Build our Pip again with these layers changed (stage=, bound=, surface=, collide=), the others as they are now.
    What hangs on the old Pip is kept (see kit.replace). Returns Pip.

    The eyes and the paint, binding and Collision layers go on once the old Pip is taken apart, so what they need is
    checked first (char_paint.ready, char_skin.ready): what is missing fails the page with Pip as it was."""
    now = layers()
    now.update(changes)
    if now["stage"] < FINAL:
        now["bound"] = now["surface"] = now["collide"] = 0
    if now["surface"]:
        from . import char_paint
        char_paint.ready(now["surface"])
    if now["bound"]:
        from . import char_skin
        char_skin.ready(rig(as_is=True), now["bound"])

    def build():
        o = kit.mesh_object(BODY, cage(now["stage"]), collection(), smooth=now["stage"] >= SMOOTH)
        if now["stage"] >= SHAPE:                # (the colour comes with the shaping page)
            kit.paint(o, kit.material("Pip Skin", colour=SKIN, roughness=0.55))
        _mods(o, now["stage"])
        for k, v in now.items():
            o["pip_" + k] = v
        return o
    o = kit.replace(BODY, build)
    if now["stage"] >= EYE:
        _eyes(o)                                 # (on the body as it is before binding: its rest shape)
    else:
        for e in [bpy.data.objects.get(n) for n in EYES]:
            if kit.mine(e):
                kit.remove_tree(e)
    if now["surface"]:
        from . import char_paint
        char_paint.surface(o, now["surface"])
    if now["bound"]:
        from . import char_skin
        char_skin.bind(o, rig(), now["bound"])
    if now["collide"]:
        from . import char_cloth
        char_cloth.collide(o)                    # (last in the stack: cloth meets the posed, smoothed body)
    return o


def body():
    """Pip as it is (yours or ours), out of Edit Mode and Sculpt Mode (see out_of_mode), or our finished, unbound body
    when there is none."""
    return out_of_mode(kit.need(BODY, lambda: pip(stage=FINAL, bound=0, surface=0), kind="MESH"))


# -- the bones -------------------------------------------------------------------------------------------------------
# (name, head, tail, parent, connected, deforms). Knees bend slightly forward and elbows slightly back, so IK knows
# which way they fold. The .R side is made by Armature > Symmetrize.
BONES = [
    ("root", (0, 0, 0), (0, 0.30, 0), None, False, False),
    ("hips", (0, 0, 0.44), (0, 0, 0.56), "root", False, True),
    ("spine", (0, 0, 0.56), (0, 0, 0.67), "hips", True, True),
    ("chest", (0, 0, 0.67), (0, 0, 0.80), "spine", True, True),
    ("neck", (0, 0, 0.80), (0, 0, 0.87), "chest", True, True),
    ("head", (0, 0, 0.87), (0, 0, 1.24), "neck", True, True),
    ("thigh.L", (LEG_X, 0, 0.42), (LEG_X, -0.012, 0.235), "hips", False, True),
    ("shin.L", (LEG_X, -0.012, 0.235), (LEG_X, 0, 0.065), "thigh.L", True, True),
    ("foot.L", (LEG_X, 0, 0.065), (LEG_X, -0.14, 0.02), "shin.L", True, True),
    ("shoulder.L", (0.02, 0, 0.74), (W, 0, ARM_Z), "chest", False, True),
    ("upper_arm.L", (W, 0, ARM_Z), (0.325, 0.012, ARM_Z), "shoulder.L", True, True),
    ("forearm.L", (0.325, 0.012, ARM_Z), (0.445, 0, ARM_Z), "upper_arm.L", True, True),
    ("hand.L", (0.445, 0, ARM_Z), (0.545, 0, ARM_Z), "forearm.L", True, True),
]
BODY_BONES = "Body"             # the bone collection of the bones above


def mirrored(name):
    return name[:-2] + ".R" if name.endswith(".L") else name


def all_bones(names=None):
    """BONES (or only these names) with the .R copies of the .L ones, as Symmetrize makes them."""
    out = []
    for name, head, tail, parent, connect, deform in BONES:
        if names is not None and name not in names:
            continue
        out.append((name, head, tail, parent, connect, deform))
        if name.endswith(".L"):
            flip = lambda p: (-p[0], p[1], p[2])
            out.append((mirrored(name), flip(head), flip(tail), parent and mirrored(parent), connect, deform))
    return out


def edit_rig(o, fn):
    """Run fn(armature data) with `o` in Edit Mode (edit_bones available), then back to Object Mode."""
    kit.object_mode()
    vl = bpy.context.view_layer
    for x in vl.objects:
        x.select_set(False)
    o.select_set(True)
    vl.objects.active = o
    bpy.ops.object.mode_set(mode="EDIT")
    try:
        fn(o.data)
    finally:
        bpy.ops.object.mode_set(mode="OBJECT")


def build_rig(names=None, symmetric=True, collections=True, extra=None, setup=None):
    """A new rig object of ours (not yet named in the scene: use with kit.put / rig()): the bones of BONES (only
    `names` if given; symmetric adds the .R side), each with its roll recalculated as Armature > Bone Roll >
    Recalculate > Global +Z axis does... except arms and legs, which keep 0. extra(arm) adds bones in Edit Mode;
    setup(o) runs in Object Mode afterwards (constraints, bone collections, custom shapes)."""
    arm = bpy.data.armatures.new(RIG)
    o = kit.new_object(RIG, arm, collection())
    o.show_in_front = True
    arm.show_names = True                        # (char_rig page 2: Names and In Front ticked)
    arm.display_type = "OCTAHEDRAL"
    spec = all_bones(names) if symmetric else [b for b in BONES if names is None or b[0] in names]

    def make(a):
        for name, head, tail, parent, connect, deform in spec:
            b = a.edit_bones.new(name)
            b.head, b.tail, b.roll = head, tail, 0.0
            b.use_deform = deform
        for name, _h, _t, parent, connect, _d in spec:
            if parent and parent in a.edit_bones:
                a.edit_bones[name].parent = a.edit_bones[parent]
                a.edit_bones[name].use_connect = connect
        if extra:
            extra(a)
    edit_rig(o, make)
    if collections:
        bc = arm.collections.get(BODY_BONES) or arm.collections.new(BODY_BONES)
        for name, *_rest in spec:
            bc.assign(arm.bones[name])
    if setup:
        setup(o)
    return o


def bones(o):
    """The bones of the rig `o` as they are now. A bone added, renamed or changed in Edit Mode reaches the rig's bones
    only when the rig leaves Edit Mode, so a rig in Edit Mode has its edit bones written to them first (it stays in
    Edit Mode)."""
    if o.mode == "EDIT":
        o.update_from_editmode()
    return o.data.bones


def unfinished(o):
    """Is `o` a rig of ours that has not got every bone yet (the bones tutorial's early pages make one)? Its bones are
    read as they are now, in Edit Mode too (see bones)."""
    return kit.mine(o) and (o.type != "ARMATURE" or not {n for n, *_r in all_bones()} <= set(bones(o).keys()))


def out_of_mode(o):
    """Take `o` out of Edit Mode or Sculpt Mode (what was changed in it is kept), the active object staying as it was.
    Returns `o`. Blender evaluates nothing of an object in Edit Mode: not a rig's pose, nor a mesh's Multires levels.
    An object can be left in a mode while another one is active (unticking its collection's checkbox in the Outliner
    and ticking it again does that), and kit.object_mode, where a page starts, takes only the active one out of it."""
    vl = bpy.context.view_layer
    if o is None or o.mode not in ("EDIT", "SCULPT") or o.name not in vl.objects:
        return o
    kit.evaluated(o, leave=True)
    keep = vl.objects.active
    vl.objects.active = o
    bpy.ops.object.mode_set(mode="OBJECT")
    vl.objects.active = keep if keep is not None and keep.name in vl.objects else None
    return o


def rig(build=None, as_is=False):
    """Our rig as it is now, or the finished one (char_rig's last page) when there is none. With `build`, our rig is
    built again by build() (keeping what hangs on it: the body, the eyes, the hat...; see kit.replace).

    A rig of ours from the bones tutorial's early pages counts as none, as nothing can be bound to it: it is built
    again finished, with the IK tutorial's controls when it has them, as char_rig's pages keep them. A rig of yours
    is used as it is. Either is handed back out of Edit Mode, so that Blender evaluates its pose (see out_of_mode);
    with as_is, as it is (in Edit Mode too), for a check that must change nothing when it fails (char_skin.ready)."""
    if build is not None:
        return kit.replace(RIG, build)
    o = bpy.data.objects.get(RIG)
    if unfinished(o):
        from . import char_rig
        pose = int(o.get("pip_pose", 0)) if o.type == "ARMATURE" else 0
        return rig(build=lambda: char_rig._rig(char_rig.POSE, pose))
    o = kit.need(RIG, lambda: build_rig(), kind="ARMATURE")
    return o if as_is else out_of_mode(o)


def is_bound(o, rig_object):
    """Is our Pip `o` really bound to `rig_object`: finished, its binding layer on, parented to the rig and with an
    Armature modifier using it (the layer alone is not enough: the rig may have been deleted since)?"""
    now = layers(o)
    return (now["stage"] >= FINAL and bool(now["bound"]) and o.parent is rig_object
            and any(m.type == "ARMATURE" and m.object is rig_object for m in o.modifiers))


def bound():
    """Pip bound to the rig (char_skin's last page), building whatever is missing (a rig of ours without every bone
    counts as missing: see rig); returns (body, rig). A Pip that is used as it is gets its collection switched on when
    it is off, as kit.need does (see kit.bring_in), and is taken out of Edit Mode and Sculpt Mode (see out_of_mode)."""
    r = rig(as_is=True)
    o = bpy.data.objects.get(BODY)
    if o is None or (kit.mine(o) and not is_bound(o, r)):
        from . import char_skin
        o = pip(stage=FINAL, bound=char_skin.LAST)
    else:
        out_of_mode(kit.bring_in(o))
    return o, rig()


# -- small helpers for the character pages -----------------------------------------------------------------------------
@contextlib.contextmanager
def at_hand(*objs):
    """For an operator that works on the selection (Ctrl + P, a bake): while it runs, these objects are in the view
    layer, shown, selectable and rendered, whatever is switched off on them or their collections in the Outliner. They
    are linked into the scene's own collection meanwhile, which is never off, and their own switches are put back
    afterwards. Their collections' switches are not touched: switching a collection on is kit.switch_on's."""
    scene, vl = bpy.context.scene, bpy.context.view_layer
    linked, hidden, off = [], [], []
    try:
        for x in objs:
            if x.name not in scene.collection.objects:
                scene.collection.objects.link(x)
                linked.append(x)
        vl.update()
        hidden = [x for x in objs if x.hide_get()]
        for x in objs:                           # (its own Disable in Viewports, Disable Selection, Disable in Renders)
            for s in ("hide_viewport", "hide_select", "hide_render"):
                if getattr(x, s):
                    setattr(x, s, False)
                    off.append((x, s))
        for x in hidden:
            x.hide_set(False)
        vl.update()
        yield
    finally:
        for x, s in off:
            setattr(x, s, True)
        for x in hidden:
            x.hide_set(True)
        for x in linked:
            scene.collection.objects.unlink(x)
        vl.update()


def pose_mode(o):
    kit.show(o, frame=False)
    bpy.ops.object.mode_set(mode="POSE")


def bone_parent(o, rig_object, bone):
    """Parent `o` to a bone, keeping where it is (what Ctrl + P > Bone does in Pose Mode)."""
    from mathutils import Matrix
    bpy.context.view_layer.update()
    mw = o.matrix_world.copy()
    o.pop(kit.HELD, None)                        # (a fresh offset: forget one kept while a bone was missing)
    o.parent = rig_object
    o.parent_type = "BONE"
    o.parent_bone = bone
    pb = rig_object.pose.bones[bone]
    tail = rig_object.matrix_world @ pb.matrix @ Matrix.Translation((0, pb.length, 0))
    o.matrix_parent_inverse = tail.inverted()
    o.matrix_basis = mw
    return o


def turn(rig_object, bone, axis, degrees):
    """Pose `bone` turned `degrees` about a world `axis` through its head (what R, then the axis key, then the
    angle does in Pose Mode), on top of its rest position. The axis is taken with the bone's parents at rest: that
    matches Pose Mode for a bone whose parents are not turned, or are turned about the same axis (a knee bent the
    way its thigh lifts). Returns the pose bone."""
    from mathutils import Quaternion
    pb = rig_object.pose.bones[bone]
    rest = (rig_object.matrix_world.to_quaternion() @ pb.bone.matrix_local.to_quaternion())
    world = Quaternion(Vector(axis).normalized(), math.radians(degrees))
    pb.rotation_mode = "QUATERNION"
    pb.rotation_quaternion = rest.inverted() @ world @ rest
    return pb


def rest_pose(rig_object):
    """Every bone back to its rest position (Pose Mode: A, then Alt + G, Alt + R, Alt + S)."""
    for pb in rig_object.pose.bones:
        pb.location = (0, 0, 0)
        pb.rotation_quaternion = (1, 0, 0, 0)
        pb.rotation_euler = (0, 0, 0)
        pb.scale = (1, 1, 1)
