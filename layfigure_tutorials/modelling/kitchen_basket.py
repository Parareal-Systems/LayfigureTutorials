"""An egg basket: a slatted wooden basket with a bent handle, and six eggs in it.

Teaches: shaping cubes in Edit Mode with exact numbers; the Mirror workflow (loop cut down the middle, delete half,
Mirror with Clipping, then model one corner and see all four follow); extruding a face; duplicating in Edit Mode;
a frame from a plane (Inset, delete the middle, Solidify); Bevel modifiers; a cylinder with loop cuts bent by a
Simple Deform modifier; Subdivision Surface; UV spheres made into eggs with proportional editing; linked duplicates
(Alt + D); parenting the parts to the base.
"""
import math

import bmesh
import bpy
from mathutils import Vector

from . import kit, layout

KEY = "kitchen_basket"
TITLE = "An egg basket"
EGGS = 6
OBJECTS = (["Egg Basket", "Egg Basket Sides", "Egg Basket Rim", "Egg Basket Handle"]
           + [f"Egg Basket Egg {k}" for k in range(1, EGGS + 1)])

# Sizes in metres, in the basket's own frame: origin in the middle of the base, on the table.
BASE = (0.145, 0.105, 0.012)            # half length, half width, thickness
SLAT_X, SLAT_Y = 0.14, 0.10             # the slats' outer faces
SLAT_T = 0.008                          # slat thickness
SLAT_H = 0.022                          # slat height
ROW_Z = 0.018                           # the bottom of the first row
ROW_STEP = 0.034                        # row to row (Shift + D, Z)
POST = (0.143, 0.129, 0.103, 0.089)     # a corner post: x from, x to, y from, y to (negated: the front left one)
RIM_Z, RIM_H, RIM_W = 0.080, 0.014, 0.016     # the rim: its bottom, height, width (the Inset)
BEVEL = 0.0015
ARCH = BASE[0] - RIM_W / 2              # the handle's arch radius: to the middle of the rim (0.137)
ROD = 0.006                             # the handle's radius
SINK = 0.006                            # how far the handle's ends go into the rim
CUTS = 24                               # loop cuts along the handle
EGG_R, EGG_LONG = 0.022, 1.27           # a UV sphere's radius, then S Z 1.27
EGG_SCALE, EGG_PROP = 0.72, 0.045       # proportional scale of the top: S Shift + Z 0.72, Proportional Size
# (x, y, z, turn about Z, tilt) of each egg, lying on its side inside the basket
EGG_SPOTS = [(-0.062, 0.034, 0.0, 80, 0), (0.012, -0.042, 0.0, 97, -3), (-0.050, -0.040, 0.0, 84, 4),
             (0.004, 0.038, 0.0, 101, -5), (0.085, 0.002, 0.0, 6, 3), (-0.024, -0.002, 1.0, 92, 8)]


def _spot():
    x, y, z, _turn = layout.KITCHEN["Egg Basket"]
    return x, y, z


def _box(bm, x0, x1, y0, y1, z0, z1, skip=()):
    """A box from its corners; `skip` names faces left open: 'x1' (the right end) etc."""
    v = {(i, j, k): bm.verts.new((x, y, z)) for i, x in enumerate((x0, x1)) for j, y in enumerate((y0, y1))
         for k, z in enumerate((z0, z1))}
    faces = {"x0": [(0, 0, 0), (0, 0, 1), (0, 1, 1), (0, 1, 0)], "x1": [(1, 0, 0), (1, 1, 0), (1, 1, 1), (1, 0, 1)],
             "y0": [(0, 0, 0), (1, 0, 0), (1, 0, 1), (0, 0, 1)], "y1": [(0, 1, 0), (0, 1, 1), (1, 1, 1), (1, 1, 0)],
             "z0": [(0, 0, 0), (0, 1, 0), (1, 1, 0), (1, 0, 0)], "z1": [(0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1)]}
    return [bm.faces.new([v[c] for c in cs]) for name, cs in faces.items() if name not in skip]


def _corner_slat(bm, z0, z1):
    """One slat bent round the front left corner: half the front slat and half the left one, open where the
    Mirror joins them (x = 0 and y = 0). The loop cut near the end makes the small corner block whose inside face
    was extruded along Y."""
    xo, yo, t = -SLAT_X, -SLAT_Y, SLAT_T
    plan = {"A": (xo, yo), "B": (xo + t, yo), "C": (0.0, yo), "D": (0.0, yo + t), "E": (xo + t, yo + t),
            "F": (xo, yo + t), "G": (xo, 0.0), "H": (xo + t, 0.0)}
    lo = {k: bm.verts.new((x, y, z0)) for k, (x, y) in plan.items()}
    hi = {k: bm.verts.new((x, y, z1)) for k, (x, y) in plan.items()}
    for quad in ("BCDE", "ABEF", "FEHG"):                  # front, corner, side: top up, bottom down
        bm.faces.new([hi[c] for c in quad])
        bm.faces.new([lo[c] for c in reversed(quad)])
    for a, b in ("AB", "BC", "DE", "EH", "GF", "FA"):       # the walls round the outside of the plan
        bm.faces.new([lo[a], lo[b], hi[b], hi[a]])


def _sides(base, stage):
    """3 half a front slat, 4 mirrored, 5 bent round the corner, 6 two rows and a corner post, 8 bevelled."""
    def build():
        bm = bmesh.new()
        if stage < 5:
            _box(bm, -SLAT_X, 0.0, -SLAT_Y, -SLAT_Y + SLAT_T, ROW_Z, ROW_Z + SLAT_H, skip=("x1",))
        else:
            for row in range(2 if stage >= 6 else 1):
                z0 = ROW_Z + row * ROW_STEP
                _corner_slat(bm, z0, z0 + SLAT_H)
        if stage >= 6:
            x0, x1, y0, y1 = POST
            for f in _box(bm, -x0, -x1, -y0, -y1, BASE[2], RIM_Z):
                f.material_index = 1
        o = kit.mesh_object("Egg Basket Sides", bm, kit.collection("Kitchen"), parent=base)
        kit.paint(o, "Wicker", "Wood") if stage >= 6 else kit.paint(o, "Wicker")
        if stage >= 4:
            kit.mod(o, "MIRROR", use_axis=(True, True, False), use_clip=True, use_mirror_merge=True)
        if stage >= 8:
            kit.mod(o, "BEVEL", width=BEVEL, segments=2, limit_method="ANGLE")
        return o
    return build


def _base(stage):
    """2 a board from a cube, 8 bevelled, 11 turned to its place."""
    def build():
        bm = bmesh.new()
        _box(bm, -BASE[0], BASE[0], -BASE[1], BASE[1], 0.0, BASE[2])
        o = kit.mesh_object("Egg Basket", bm, kit.collection("Kitchen"), location=_spot())
        if stage >= 11:
            o.rotation_euler.z = math.radians(layout.KITCHEN["Egg Basket"][3])
        kit.paint(o, "Wicker")
        if stage >= 8:
            kit.mod(o, "BEVEL", width=BEVEL, segments=2, limit_method="ANGLE")
        return o
    return kit.put("Egg Basket", build)


def _rim(base, stage):
    """7 a plane inset into a frame and given height with Solidify, 8 bevelled."""
    def build():
        bm = bmesh.new()
        ox, oy, ix, iy = BASE[0], BASE[1], BASE[0] - RIM_W, BASE[1] - RIM_W
        outer = [bm.verts.new((x, y, RIM_Z)) for x, y in ((-ox, -oy), (ox, -oy), (ox, oy), (-ox, oy))]
        inner = [bm.verts.new((x, y, RIM_Z)) for x, y in ((-ix, -iy), (ix, -iy), (ix, iy), (-ix, iy))]
        for k in range(4):
            bm.faces.new([outer[k], outer[(k + 1) % 4], inner[(k + 1) % 4], inner[k]])   # facing up
        o = kit.mesh_object("Egg Basket Rim", bm, kit.collection("Kitchen"), parent=base)
        kit.paint(o, "Wood")
        kit.mod(o, "SOLIDIFY", thickness=RIM_H, offset=1.0)
        if stage >= 8:
            kit.mod(o, "BEVEL", width=BEVEL, segments=2, limit_method="ANGLE")
        return o
    return build


def _handle(base):
    """A cylinder lying along X (Rotation Y 90), 24 loop cuts along it, bent 180 degrees by Simple Deform into an
    arch whose ends stand in the middle of the rim's two short sides; then Subdivision."""
    def build():
        bm = bmesh.new()
        length = math.pi * ARCH
        segs = 12
        rings = []
        for k in range(CUTS + 2):
            z = -length / 2 + length * k / (CUTS + 1)
            rings.append([bm.verts.new((ROD * math.cos(2 * math.pi * s / segs),
                                        ROD * math.sin(2 * math.pi * s / segs), z)) for s in range(segs)])
        for a, b in zip(rings, rings[1:]):
            for s in range(segs):
                bm.faces.new([a[s], a[(s + 1) % segs], b[(s + 1) % segs], b[s]])
        bm.faces.new(list(reversed(rings[0])))
        bm.faces.new(rings[-1])
        top = RIM_Z + RIM_H + ARCH - SINK
        o = kit.mesh_object("Egg Basket Handle", bm, kit.collection("Kitchen"), location=(0, 0, top),
                            rotation=(0, math.radians(90), 0), parent=base, smooth=True)
        kit.mod(o, "SIMPLE_DEFORM", deform_method="BEND", deform_axis="Y", angle=math.radians(180))
        kit.mod(o, "SUBSURF", "Subdivision", levels=2, render_levels=2)
        return kit.paint(o, "Wood")
    return build


def _egg_mesh():
    """A UV sphere (16 segments, 8 rings) stretched to 1.27 along Z, its top end narrowed by a proportional
    scale in X and Y about the top pole (Smooth falloff)."""
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=8, radius=EGG_R)
    for v in bm.verts:
        v.co.z *= EGG_LONG
    pole = Vector((0, 0, EGG_R * EGG_LONG))
    for v in bm.verts:
        d = (v.co - pole).length
        if d < EGG_PROP:
            t = 1 - d / EGG_PROP
            w = 3 * t * t - 2 * t * t * t
            k = 1 + (EGG_SCALE - 1) * w
            v.co.x *= k
            v.co.y *= k
    me = bpy.data.meshes.new("Egg Basket Egg")
    bm.to_mesh(me)
    bm.free()
    me.shade_smooth()
    return me


def _egg(base, k):
    """Egg k: egg 1 has the mesh; the others are linked duplicates of it (Alt + D), sharing that mesh."""
    def build():
        first = bpy.data.objects.get("Egg Basket Egg 1")
        me = first.data if (k > 1 and kit.mine(first) and first.type == "MESH") else _egg_mesh()
        x, y, up, turn, tilt = EGG_SPOTS[k - 1]
        z = BASE[2] + EGG_R * 0.98 + up * 0.031
        o = kit.new_object(f"Egg Basket Egg {k}", me, kit.collection("Kitchen"), location=(x, y, z),
                           rotation=(math.radians(90), math.radians(tilt), math.radians(turn)), parent=base)
        kit.mod(o, "SUBSURF", "Subdivision", levels=2, render_levels=2)
        if k == 1:
            kit.paint(o, "Egg")
        return o
    return build


def _part(name, build, base, changed):
    """Our part `name` on `base`: built again when this page changes it, or when ours hangs on an older base."""
    o = bpy.data.objects.get(name)
    if changed or (o is not None and kit.mine(o) and o.parent is not base):
        return kit.put(name, build)
    return kit.need(name, build)


def _build(stage, only_missing=False):
    """Everything as it is at the end of page `stage`: (base, {name: piece}). only_missing: build only what is
    not there yet (final())."""
    if stage in (2, 8, 11) and not only_missing:
        base = _base(stage)
    else:
        base = kit.need("Egg Basket", lambda: _base(stage))
    made = {"Egg Basket": base}
    plan = [("Egg Basket Sides", lambda: _sides(base, stage), 3, (3, 4, 5, 6, 8)),
            ("Egg Basket Rim", lambda: _rim(base, stage), 7, (7, 8)),
            ("Egg Basket Handle", lambda: _handle(base), 9, (9,))]
    plan += [(f"Egg Basket Egg {k}", (lambda k=k: _egg(base, k)), 10 if k == 1 else 11, (10,) if k == 1 else (11,))
             for k in range(1, EGGS + 1)]
    for name, make, first, changes in plan:
        if stage >= first:
            made[name] = _part(name, make(), base, stage in changes and not only_missing)
    return base, made


def page(stage, show=None):
    def do():
        base, made = _build(stage)
        kit.show(*[made[n] for n in (show or ["Egg Basket"])])
    return do


def final():
    base, made = _build(11, only_missing=True)
    return [made[n] for n in OBJECTS]


def check():
    from mathutils.bvhtree import BVHTree
    base = bpy.data.objects["Egg Basket"]
    parts = {n: bpy.data.objects[n] for n in OBJECTS}
    stacks = {n: [m.type for m in o.modifiers] for n, o in parts.items()}
    assert stacks["Egg Basket"] == ["BEVEL"], stacks
    assert stacks["Egg Basket Sides"] == ["MIRROR", "BEVEL"], stacks
    assert stacks["Egg Basket Rim"] == ["SOLIDIFY", "BEVEL"], stacks
    assert stacks["Egg Basket Handle"] == ["SIMPLE_DEFORM", "SUBSURF"], stacks
    mirror = parts["Egg Basket Sides"].modifiers[0]
    assert tuple(mirror.use_axis) == (True, True, False) and mirror.use_clip
    assert all(o.parent is base for n, o in parts.items() if n != "Egg Basket"), "every part hangs on the base"
    eggs = [parts[f"Egg Basket Egg {k}"] for k in range(1, EGGS + 1)]
    assert len({e.data.name for e in eggs}) == 1, "the eggs are linked duplicates of one mesh"
    assert abs(math.degrees(base.rotation_euler.z) - layout.KITCHEN["Egg Basket"][3]) < 1e-3

    dg = bpy.context.evaluated_depsgraph_get()
    inv = base.matrix_world.inverted()

    def local(o):
        """The evaluated mesh of `o` in the basket's own frame: (vertices, polygons)."""
        ev = o.evaluated_get(dg)
        me = ev.to_mesh()
        m = inv @ o.matrix_world
        vs = [m @ v.co for v in me.vertices]
        ps = [tuple(p.vertices) for p in me.polygons]
        ev.to_mesh_clear()
        return vs, ps

    meshes = {n: local(o) for n, o in parts.items()}

    def box(names):
        pts = [v for n in names for v in meshes[n][0]]
        return Vector([min(p[i] for p in pts) for i in range(3)]), Vector([max(p[i] for p in pts) for i in range(3)])

    lo, hi = box(["Egg Basket", "Egg Basket Sides", "Egg Basket Rim"])
    size = hi - lo
    assert abs(size.x - 2 * BASE[0]) < 0.002 and abs(size.y - 2 * BASE[1]) < 0.002, size   # 29 x 21 cm
    assert abs(hi.z - (RIM_Z + RIM_H)) < 0.001 and abs(lo.z) < 1e-4, (lo.z, hi.z)     # on the table, 9.4 cm deep
    hlo, hhi = box(["Egg Basket Handle"])
    assert 0.22 < hhi.z < 0.24, hhi.z                                                  # the arch's top
    assert RIM_Z < hlo.z < RIM_Z + RIM_H, hlo.z                                        # its ends stand in the rim
    assert BASE[0] - RIM_W < hhi.x < BASE[0] and abs(hhi.x + hlo.x) < 0.002, (hlo.x, hhi.x)
    # the eggs: inside the basket, on the base or on other eggs, none passing through another or the basket
    trees = {n: BVHTree.FromPolygons(*meshes[n]) for n in parts}
    for e in eggs:
        elo, ehi = box([e.name])
        assert elo.z > BASE[2] - 0.001 and ehi.z < RIM_Z + RIM_H, (e.name, elo.z, ehi.z)
        assert -BASE[0] + RIM_W < elo.x and ehi.x < BASE[0] - RIM_W and -BASE[1] + RIM_W < elo.y \
            and ehi.y < BASE[1] - RIM_W, (e.name, elo, ehi)
        for n in parts:
            if n != e.name and n != "Egg Basket":
                assert not trees[e.name].overlap(trees[n]), f"{e.name} passes through {n}"
    # an egg, not a ball: longer than wide, and one end narrower than the other
    vs = eggs[0].data.vertices
    zs = [v.co.z for v in vs]
    top = max(math.hypot(v.co.x, v.co.y) for v in vs if v.co.z > 0.5 * max(zs))
    bottom = max(math.hypot(v.co.x, v.co.y) for v in vs if v.co.z < 0.5 * min(zs))
    assert max(zs) - min(zs) > 1.2 * 2 * EGG_R * 0.98 and top < 0.85 * bottom, (top, bottom)
    assert [m.name for m in parts["Egg Basket Sides"].data.materials] == ["Wicker", "Wood"]


PAGES = [
    dict(title="What you will make",
         goal="A slatted egg basket, 29 by 21 cm, with an arched handle and six eggs. You model one corner of the "
              "sides, and a Mirror makes the other three.",
         steps=["Press Ctrl + N > General for a new file (File > New > General). Or keep your kitchen: the basket "
                "stands on the dining table, 0.76 m up.",
                "Delete the default cube: click it, press X (delete) and pick Delete.",
                "Hover over the 3D view and look around: middle mouse drag orbits, Shift + middle mouse drag pans "
                "and the mouse wheel zooms.",
                "Press Numpad 7 for the view from the top. Numpad . (full stop) zooms to whatever is selected."],
         keys=[("Ctrl + N", "new file menu"), ("Click", "select"), ("X", "delete"),
               ("Middle mouse drag", "orbit the view"), ("Shift + middle mouse drag", "pan the view"),
               ("Mouse wheel", "zoom"), ("Numpad 7", "top view"), ("Numpad .", "zoom to the selection"),
               ("Ctrl + Z", "undo")],
         note="On every page, Do It for Me jumps to the end of that page, so you can start anywhere. An object of "
              "yours with the same name is kept (renamed and hidden). Ctrl + Z undoes a Do It for Me."),
    dict(title="The base",
         goal="Start with the base, a board 29 by 21 cm and 12 mm thick. Shape it from a cube in Edit Mode, so its "
              "origin (the point it turns and scales round) stays in the middle of its underside.",
         steps=["Press Shift + A (add menu) > Mesh > Cube. In the sidebar (N), Item tab, set Location X 0.8, "
                "Y -0.72, Z 0.76.",
                "Press F2 (rename) and name it Egg Basket.",
                "Press Shift + S (snap menu) > Cursor to Selected: everything you add next lands here, in the "
                "basket's middle.",
                "Press Tab (Edit Mode on and off), then A (select all). The cube is 2 m across, so type S, X, 0.145, "
                "Enter; S, Y, 0.105, Enter; S, Z, 0.006, Enter.",
                "Press G (move), Z, 0.006, Enter to lift it onto the table. Press Tab.",
                "Properties editor (bottom right) > Material tab (the red sphere): click New and name it Wicker, a "
                "warm light brown."],
         keys=[("Shift + A", "add menu"), ("N", "sidebar"), ("F2", "rename"), ("Shift + S", "snap menu"),
               ("Tab", "Edit Mode on and off"), ("A", "select all"), ("S", "scale"),
               ("X", "(while scaling) only along X"), ("Enter", "confirm"), ("Y", "only along Y"),
               ("Z", "only up and down"), ("G", "move"), ("Ctrl + A", "apply menu")],
         note="Scaling in Edit Mode changes the mesh, so the object's Scale stays 1, 1, 1 and modifiers behave. If "
              "you scale in Object Mode, press Ctrl + A > Scale (Object menu > Apply > Scale) before adding "
              "modifiers.",
         do=page(2)),
    dict(title="Half a slat",
         goal="The sides are thin slats. Make the front one from a cube and delete its right half: a Mirror on the "
              "next page brings it back and keeps both halves alike.",
         steps=["In Object Mode, press Shift + A > Mesh > Cube: it lands at the 3D cursor. Press F2 and name it Egg "
                "Basket Sides.",
                "Press Tab, A, then S, X, 0.14, Enter; S, Y, 0.004, Enter; S, Z, 0.011, Enter. That makes a slat "
                "28 cm long, 8 mm thick and 22 mm high.",
                "Press G, Y, -0.096, Enter, then G, Z, 0.029, Enter: the slat moves to the front edge, just above "
                "the base.",
                "Hover over one of the slat's long edges and press Ctrl + R (loop cut): a yellow loop shows across "
                "the middle. Click, then right-click to leave it exactly in the middle.",
                "Press 1 (vertex select), Numpad 1 (front view) and Alt + Z (X-ray: select through). Press B (box "
                "select) and drag a box round the points at the right end only, not the new loop.",
                "Press X (delete) > Vertices. Press Alt + Z again, then Tab."],
         keys=[("Shift + A", "add menu"), ("F2", "rename"), ("Tab", "Edit Mode on and off"), ("A", "select all"),
               ("S", "scale"), ("X", "only along X; delete menu"), ("Enter", "confirm"), ("Y", "only along Y"),
               ("Z", "only up and down"), ("G", "move"), ("Ctrl + R", "loop cut"), ("Click", "confirm the cut"),
               ("Right-click", "(while sliding) leave it centred"), ("1", "vertex select"),
               ("Numpad 1", "front view"), ("Alt + Z", "X-ray on and off"), ("B", "box select")],
         note="X-ray matters for box select: without it, B only picks the points you can see, and the ones at the "
              "back are left out.",
         do=page(3, ["Egg Basket Sides"])),
    dict(title="Mirror it",
         goal="A Mirror modifier shows the deleted half again, mirrored across the basket's middle. Mirror it "
              "across Y as well, and the front slat makes the back one too.",
         steps=["Click Egg Basket Sides. Properties editor > Modifier tab (the blue wrench) > Add Modifier > "
                "Generate > Mirror.",
                "Under Axis, also click Y, so it turns blue next to X.",
                "Tick Clipping: points on the middle line stay on it, so the two halves never pull apart or "
                "overlap.",
                "Leave Merge on: it joins the halves into one slat."],
         keys=[("Click", "select")],
         note="Mirror flips across the object's origin, not the world's centre. If the copy lands in the wrong "
              "place, the origin is off: fix it with Object > Set Origin.",
         do=page(4, ["Egg Basket Sides"])),
    dict(title="Round the corner",
         goal="Make the left end of the slat turn the corner and run along the short side. Thanks to the Mirror, "
              "all four corners do the same as you work on one.",
         steps=["Press Tab. Hover over a long edge, press Ctrl + R, click and right-click: a new loop in the middle "
                "of the half slat.",
                "With the new loop still selected, press G, X, -0.062, Enter. It moves to 8 mm from the left end, "
                "cutting off a small corner block.",
                "Press 3 (face select). Orbit (middle mouse drag) to see the inside of the slat, and click the "
                "corner block's inside face: the 8 mm square facing the back.",
                "Press E (extrude), type 0.092 and press Enter: the face is pulled out along the short side, to the "
                "middle line.",
                "Its end face now lies on the mirror line, inside the finished slat. Press X > Faces to delete it.",
                "Press Tab: one slat now runs all round."],
         keys=[("Tab", "Edit Mode on and off"), ("Ctrl + R", "loop cut"), ("Click", "confirm; select a face"),
               ("Right-click", "(while sliding) leave it centred"), ("G", "move"),
               ("X", "only along X; delete menu"), ("Enter", "confirm"), ("3", "face select"),
               ("Middle mouse drag", "orbit the view"), ("E", "extrude")],
         note="A face left on the mirror line is a hidden wall inside the slat. It gives dark smudges once the mesh "
              "is smoothed or bevelled, so delete faces that sit on a mirror line.",
         do=page(5, ["Egg Basket Sides"])),
    dict(title="A second row and the corner posts",
         goal="Two rows of slats with a gap between them, held by a post in each corner.",
         steps=["Click Egg Basket Sides and press Tab, then A, Shift + D (duplicate), Z, 0.034, Enter: a second row, "
                "12 mm above the first.",
                "Press Shift + A > Cube. In Edit Mode it joins the same mesh, at the 3D cursor.",
                "Press S, X, 0.007, Enter; S, Y, 0.007, Enter; S, Z, 0.034, Enter: a post 14 mm square and 68 mm "
                "tall.",
                "In the Mirror modifier, untick Clipping for now: the post has to cross the middle line. Press G, X, "
                "-0.136, Enter; G, Y, -0.096, Enter; G, Z, 0.046, Enter.",
                "The post now stands in the front left corner, from the base up to where the rim will sit. Tick "
                "Clipping again: the Mirror puts a post in every corner.",
                "Material tab: click + for a second slot, then New, and name it Wood (a darker brown). With the "
                "post still selected, click Assign. Press Tab."],
         keys=[("Click", "select"), ("Tab", "Edit Mode on and off"), ("A", "select all"),
               ("Shift + D", "duplicate"), ("Z", "only up and down"), ("Enter", "confirm"),
               ("Shift + A", "(Edit Mode) add to this mesh"), ("S", "scale"), ("X", "only along X"),
               ("Y", "only along Y"), ("G", "move"), ("Ctrl + Z", "undo")],
         note="Forgot to untick Clipping? The post stays squashed against the middle line. Press Ctrl + Z, untick "
              "Clipping and move it again.",
         do=page(6, ["Egg Basket Sides"])),
    dict(title="The rim",
         goal="A frame round the top, made from a plane: inset it, delete the middle, and give it height with "
              "Solidify.",
         steps=["In Object Mode, press Shift + A > Mesh > Plane. Press F2 and name it Egg Basket Rim.",
                "Press Tab, A, then S, X, 0.145, Enter and S, Y, 0.105, Enter (the base's size). Press G, Z, 0.08, "
                "Enter.",
                "Press I (inset), move the mouse inwards, type 0.016 and press Enter: an inset 16 mm wide.",
                "Press X > Faces to delete the middle face, leaving the frame. Press Tab.",
                "Add Modifier > Generate > Solidify (it gives a surface thickness): Thickness 0.014, Offset 1 "
                "(upwards).",
                "Material tab: click the sphere button beside New and pick Wood."],
         keys=[("Shift + A", "add menu"), ("F2", "rename"), ("Tab", "Edit Mode on and off"), ("A", "select all"),
               ("S", "scale"), ("X", "only along X; delete menu"), ("Enter", "confirm"), ("Y", "only along Y"),
               ("G", "move"), ("Z", "only up and down"), ("I", "inset faces"), ("Alt + N", "normals menu")],
         note="Offset 1 grows the rim the way its faces point, here upwards. If it grows down, the plane is upside "
              "down: press Tab, A, then Alt + N (normals: the way faces point) > Flip.",
         do=page(7, ["Egg Basket Rim"])),
    dict(title="Rounded edges",
         goal="Real wood is never razor sharp. A small Bevel on the base, the sides and the rim catches the light "
              "along every edge.",
         steps=["Click Egg Basket. Add Modifier > Generate > Bevel: Amount 0.0015 m, Segments 2, Limit Method "
                "Angle.",
                "Do the same for Egg Basket Sides (below its Mirror) and Egg Basket Rim (below its Solidify).",
                "Press Numpad . to frame the selected part, then zoom in on a corner with the mouse wheel. The edges "
                "are rounded and the flat faces stay flat."],
         keys=[("Click", "select"), ("Numpad .", "zoom to the selection"), ("Mouse wheel", "zoom")],
         note="Keep the Bevel last, below Mirror and Solidify: it can only round edges that exist by then.",
         do=page(8, ["Egg Basket", "Egg Basket Sides", "Egg Basket Rim"])),
    dict(title="A bent handle",
         goal="The handle is a straight rod, cut into many short pieces and bent into an arch by a Simple Deform "
              "modifier. Its ends stand in the middle of the rim's two short sides.",
         steps=["Press Shift + A > Mesh > Cylinder. In the Add Cylinder panel at the bottom left: Vertices 12, "
                "Radius 0.006, Depth 0.43, Rotation Y 90.",
                "In the sidebar (N), set Location Z 0.985 (0.225 m above the table). Press F2 and name it Egg Basket "
                "Handle.",
                "Press Tab. Hover over a long edge, press Ctrl + R and roll the mouse wheel up until the panel's "
                "Number of Cuts reads 24. Click, right-click, then Tab.",
                "Add Modifier > Deform > Simple Deform: Bend, Angle 180, Axis Y. The rod curls into a half circle, "
                "its ends down. Without the cuts it would only bend at its ends.",
                "Press Ctrl + 2 (Subdivision Surface, level 2), then right-click > Shade Smooth. Give it the Wood "
                "material."],
         keys=[("Shift + A", "add menu"), ("N", "sidebar"), ("F2", "rename"), ("Tab", "Edit Mode on and off"),
               ("Ctrl + R", "loop cut"), ("Mouse wheel", "(while loop cutting) more cuts"), ("Click", "confirm"),
               ("Right-click", "leave the cut centred; context menu"), ("Ctrl + 2", "Subdivision Surface, level 2")],
         note="Simple Deform bends round the object's origin: the rod's middle stays put and the rest curves away. "
              "Bent 180 degrees, the 0.43 m rod makes a half circle 0.137 m in radius, which just reaches the rim.",
         do=page(9, ["Egg Basket Handle"])),
    dict(title="An egg",
         goal="An egg is a stretched ball with one end narrower than the other. Proportional editing narrows the "
              "top end smoothly, without moving the bottom.",
         steps=["Press Shift + A > Mesh > UV Sphere. In its panel: Segments 16, Rings 8, Radius 0.022. Press F2 and "
                "name it Egg Basket Egg 1.",
                "Press Tab, A, then S, Z, 1.27, Enter: 56 mm long. Press 1 (vertex select) and click only the top "
                "point.",
                "Press O (Proportional Editing: nearby points follow, less and less). Press S, then Shift + Z (all "
                "but up and down), and type 0.72.",
                "Roll the mouse wheel until the circle reaches about two thirds of the way down (Proportional Size "
                "0.045 in the panel). Press Enter, then O again to turn it off.",
                "Press Tab, then Ctrl + 2 and right-click > Shade Smooth. Material tab: New, named Egg, a light "
                "brown.",
                "Lay it in the basket's back left corner: in the sidebar (N), set Location X 0.738, Y -0.686, "
                "Z 0.794 and Rotation X 90, Z 80."],
         keys=[("Shift + A", "add menu"), ("F2", "rename"), ("Tab", "Edit Mode on and off"), ("A", "select all"),
               ("S", "scale"), ("Z", "only up and down"), ("Enter", "confirm"), ("1", "vertex select"),
               ("Click", "select a point"), ("O", "proportional editing on and off"),
               ("Shift + Z", "(while scaling) not up and down"),
               ("Mouse wheel", "(while scaling) proportional size"), ("Ctrl + 2", "Subdivision Surface, level 2"),
               ("Right-click", "context menu"), ("N", "sidebar"), ("Ctrl + Z", "undo")],
         note="Forgot to turn O off? The next move drags half the mesh along with it: press Ctrl + Z, then O.",
         do=page(10, ["Egg Basket Egg 1"])),
    dict(title="A basket of eggs",
         goal="Fill the basket with five linked copies of the egg. Then parent every part to the base, so the "
              "basket moves as one, and turn it to its place.",
         steps=["Click the egg and press Alt + D (linked duplicate: it shares the egg's mesh). Move it with G and "
                "turn it with R, Z to its own spot.",
                "Do it four more times: five eggs on the base and one resting on top of them.",
                "In the Outliner (top right), click Egg Basket Sides, then Ctrl + click the rim, the handle, each "
                "egg and, last, Egg Basket. The last one clicked is the active one.",
                "Hover over the 3D view and press Ctrl + P (parent) > Object.",
                "Click Egg Basket only and press R, Z, 15, Enter: the whole basket turns.",
                "Press Z (shading menu) > Material Preview to see the colours."],
         keys=[("Shift + A", "add menu"), ("Tab", "Edit Mode on and off"), ("Ctrl + R", "loop cut"),
               ("E", "extrude"), ("I", "inset faces"), ("Shift + D", "duplicate"), ("O", "proportional editing"),
               ("Alt + D", "linked duplicate"), ("Ctrl + P", "parent"), ("Z", "shading menu")],
         note="Linked duplicates share one mesh: change any egg in Edit Mode and all six change.",
         do=page(11, ["Egg Basket"] + OBJECTS[1:])),
]
