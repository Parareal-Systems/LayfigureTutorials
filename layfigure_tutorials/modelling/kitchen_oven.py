"""An oven: a freestanding cooker modelled half at a time behind a Mirror modifier, matched to a front-view drawing.

Teaches: a reference image; a blockout cut in half and mirrored (Clipping); an edge loop that holds a slanted control
panel to its band; bevel weights with a Bevel modifier limited by Weight, and a second, small one limited by Angle,
with Harden Normals; an oven door whose window is an inset pushed in (inset + extrude); knobs repeated with an Array;
a handle from a Bezier curve with a Bevel depth; a hob whose four burners are one burner mirrored on two axes about
another object; a plinth.
"""
import math

import bmesh
import bpy
from mathutils import Matrix, Vector

from . import kit, layout

KEY = "kitchen_oven"
TITLE = "An oven"
OBJECTS = ["Oven", "Oven Door", "Oven Knobs", "Oven Handle", "Oven Hob", "Oven Burners", "Oven Plinth"]
REFERENCE = "Oven Reference"

# Sizes in metres. "Local" positions are from the oven's spot on the floor (layout.KITCHEN), front facing -Y.
W, D, H = 0.60, 0.60, 0.90
PLINTH = 0.08                                  # the body stands on a recessed plinth
BODY_FRONT, BODY_BACK = -0.27, 0.30            # the door adds 3 cm in front: 0.60 deep in all
BODY_Y = (BODY_FRONT + BODY_BACK) / 2          # 0.015
BODY_Z = (PLINTH + H) / 2                      # 0.49
HX, HY, HZ = W / 2, (BODY_BACK - BODY_FRONT) / 2, (H - PLINTH) / 2      # the body's half sizes
PANEL_Z = 0.78                                 # the edge loop: below it the door, above it the control panel
SLANT = 0.05                                   # the panel's top edge is pushed back this far
ROUND = 0.03                                   # the bevel on the weighted edges
SMALL = 0.004                                  # the bevel on every other edge
DOOR_W, DOOR_T, DOOR_Z = 0.57, 0.03, (0.12, 0.76)
DOOR_BACK = BODY_FRONT - 0.002
DOOR_FRONT = DOOR_BACK - DOOR_T                # y = -0.302
DOOR_Y = (DOOR_BACK + DOOR_FRONT) / 2
WINDOW_INSET, WINDOW_DEPTH = 0.07, 0.008
KNOB_R, KNOB_D, KNOBS, KNOB_STEP = 0.02, 0.02, 5, 0.10
PANEL_TILT = math.atan2(SLANT, H - PANEL_Z)    # 22.6 degrees back from upright
KNOB_TURN = math.pi / 2 - PANEL_TILT           # the knob's rotation about X, from a cylinder standing up
HANDLE_X, HANDLE_OUT, HANDLE_R, HANDLE_Z = 0.22, 0.06, 0.01, 0.725
HOB_LO, HOB_HI, HOB_T = Vector((-0.26, -0.20, H)), Vector((0.26, 0.28, H + 0.008)), 0.008
BURNER_R, BURNER_H, BURNER_AT = 0.045, 0.012, Vector((0.12, 0.11))
PLINTH_LO, PLINTH_HI = Vector((-0.28, -0.24, 0.0)), Vector((0.28, 0.28, PLINTH))

SHEET_W, SHEET_H, SHEET_Z = 0.7, 1.2, 0.5      # the reference drawing, centred on the oven, 0.5 m up


# -- placement ------------------------------------------------------------------------------------------------------
def _base():
    x, y, z, turn = layout.KITCHEN["Oven"]
    return Matrix.LocRotScale(Vector((x, y, z)), Matrix.Rotation(math.radians(turn), 3, "Z").to_quaternion(),
                              None)


_WORLD = {}       # world matrices of the parts made in this build (parents' matrices before the scene updates)


def _part(name, data, local, parent=None, smooth=False):
    """Our object `name` at `local` (a Matrix from the oven's spot), parented the way Ctrl + P > Object does it.
    A person's own object of that name is kept."""
    old = bpy.data.objects.get(name)
    if old is not None:
        kit.remove_tree(old) if kit.mine(old) else kit.park(old)
    o = kit.new_object(name, data, kit.collection("Kitchen"))
    world = _base() @ local
    if parent is not None:
        o.parent = parent
        o.matrix_parent_inverse = _WORLD[parent.name].inverted()
    o.matrix_basis = world
    _WORLD[name] = world
    kit.shade(o, smooth)
    return o


def _mesh(name, bm):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    return me


def _box(bm, lo, hi):
    r = bmesh.ops.create_cube(bm, size=1.0)
    for v in r["verts"]:
        v.co = Vector(lo[i] + (hi[i] - lo[i]) * (v.co[i] + 0.5) for i in range(3))
    return r["verts"]


def _edges(bm, *tests):
    """The edges whose two ends both pass one of `tests` (functions of a vertex position) each."""
    return [e for e in bm.edges if any(all(t(v.co) for v in e.verts) for t in tests)]


def _near(a, b):
    return abs(a - b) < 1e-5


# -- the body -------------------------------------------------------------------------------------------------------
def _body_mesh(stage):
    """The right half of the body, in its own coordinates (origin at its centre): 3 a half box, 4 with the panel's
    edge loop and its top edge pushed back, 5 with bevel weights on the rounded edges."""
    bm = bmesh.new()
    _box(bm, (0, -HY, -HZ), (HX, HY, HZ))
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.normal.x < -0.5], context="FACES_ONLY")
    if stage >= 4:
        z = PANEL_Z - BODY_Z
        ring = _edges(bm, lambda c: True)
        ring = [e for e in ring if not _near(e.verts[0].co.z, e.verts[1].co.z)]      # the upright edges
        r = bmesh.ops.subdivide_edgering(bm, edges=ring, cuts=1, profile_shape="LINEAR", smooth=0.0)
        del r
        for v in bm.verts:
            if abs(v.co.z) < 1e-5:
                v.co.z = z
        for v in bm.verts:                                     # the top front edge goes back: a slanted panel
            if _near(v.co.z, HZ) and _near(v.co.y, -HY):
                v.co.y += SLANT
    if stage >= 5:
        bw = bm.edges.layers.float.get("bevel_weight_edge") or bm.edges.layers.float.new("bevel_weight_edge")
        outer = lambda c: _near(c.x, HX)                       # noqa: E731
        for e in bm.edges:
            a, b = e.verts
            if not (outer(a.co) and outer(b.co)):
                continue
            along_y = _near(a.co.z, b.co.z)
            front = a.co.y < -HY + SLANT + 1e-5 and b.co.y < -HY + SLANT + 1e-5
            if (along_y and _near(a.co.z, HZ)) or (not along_y and (front
                                                                    or _near(a.co.y, HY) and _near(b.co.y, HY))):
                e[bw] = 1.0
    return _mesh("Oven", bm)


def _body(stage):
    o = kit.new_object("Oven", _body_mesh(stage), kit.collection("Kitchen"))
    o.matrix_basis = _base() @ Matrix.Translation((0, BODY_Y, BODY_Z))
    _WORLD["Oven"] = o.matrix_basis.copy()
    kit.paint(o, _enamel())
    kit.mod(o, "MIRROR", use_clip=True, use_mirror_merge=True)
    if stage >= 5:
        kit.mod(o, "BEVEL", "Bevel", width=ROUND, segments=4, limit_method="WEIGHT")
    if stage >= 6:
        kit.mod(o, "BEVEL", "Bevel.001", width=SMALL, segments=2, limit_method="ANGLE",
                angle_limit=math.radians(30), harden_normals=True)
        kit.shade(o, True)
    return o


# -- the parts ------------------------------------------------------------------------------------------------------
def _door(stage, body):
    bm = bmesh.new()
    z0, z1 = DOOR_Z
    _box(bm, (-DOOR_W / 2, -DOOR_T / 2, -(z1 - z0) / 2), (DOOR_W / 2, DOOR_T / 2, (z1 - z0) / 2))
    if stage >= 8:                          # the window: inset the front face, push the middle in
        front = next(f for f in bm.faces if f.normal.y < -0.5)
        bmesh.ops.inset_region(bm, faces=[front], thickness=WINDOW_INSET, depth=0.0, use_even_offset=True)
        r = bmesh.ops.extrude_face_region(bm, geom=[front])
        moved = [v for v in r["geom"] if isinstance(v, bmesh.types.BMVert)]
        bmesh.ops.translate(bm, vec=(0, WINDOW_DEPTH, 0), verts=moved)
        bmesh.ops.delete(bm, geom=[front], context="FACES")
        glass = next(f for f in bm.faces if f.normal.y < -0.5 and f.calc_center_median().y > -DOOR_T / 2 + 1e-4)
        glass.material_index = 1
    o = _part("Oven Door", _mesh("Oven Door", bm), Matrix.Translation((0, DOOR_Y, sum(DOOR_Z) / 2)), parent=body,
              smooth=True)
    kit.paint(o, _enamel(), _glass()) if stage >= 8 else kit.paint(o, _enamel())
    kit.mod(o, "BEVEL", width=SMALL, segments=2, limit_method="ANGLE", harden_normals=True)
    return o


def _knob_spot():
    """Where the first knob sits: the middle of the slanted panel, its back 2 mm into it."""
    z = (PANEL_Z + H) / 2
    y = BODY_FRONT + SLANT * (z - PANEL_Z) / (H - PANEL_Z)
    n = Vector((0, -math.cos(PANEL_TILT), math.sin(PANEL_TILT)))
    return Vector((-(KNOBS - 1) / 2 * KNOB_STEP, y, z)) + n * (KNOB_D / 2 - 0.002)


def _knobs(body):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=24, radius1=KNOB_R, radius2=KNOB_R, depth=KNOB_D)
    top = next(f for f in bm.faces if f.normal.z > 0.5)
    bmesh.ops.inset_region(bm, faces=[top], thickness=0.004, depth=0.0)
    r = bmesh.ops.extrude_face_region(bm, geom=[top])
    verts = [v for v in r["geom"] if isinstance(v, bmesh.types.BMVert)]
    bmesh.ops.delete(bm, geom=[top], context="FACES")
    bmesh.ops.translate(bm, vec=(0, 0, 0.008), verts=verts)
    bmesh.ops.scale(bm, vec=(0.2, 1, 1), verts=verts)               # S, X, 0.2: the grip
    local = Matrix.Translation(_knob_spot()) @ Matrix.Rotation(KNOB_TURN, 4, "X")
    o = _part("Oven Knobs", _mesh("Oven Knobs", bm), local, parent=body, smooth=30)
    kit.mod(o, "ARRAY", count=KNOBS, use_relative_offset=False, use_constant_offset=True,
            constant_offset_displace=(KNOB_STEP, 0, 0))
    kit.mod(o, "BEVEL", width=0.0015, segments=2, limit_method="ANGLE")
    return kit.paint(o, "Black")


def _handle(door):
    cu = bpy.data.curves.new("Oven Handle", "CURVE")
    cu.dimensions = "3D"
    sp = cu.splines.new("BEZIER")
    sp.bezier_points.add(1)
    for p, x in zip(sp.bezier_points, (-HANDLE_X, HANDLE_X)):
        p.handle_left_type = p.handle_right_type = "ALIGNED"
        p.co = (x, 0, 0)
    a, b = sp.bezier_points
    a.handle_right, a.handle_left = (-HANDLE_X, -HANDLE_OUT, 0), (-HANDLE_X, HANDLE_OUT, 0)
    b.handle_left, b.handle_right = (HANDLE_X, -HANDLE_OUT, 0), (HANDLE_X, HANDLE_OUT, 0)
    cu.bevel_mode = "ROUND"
    cu.bevel_depth = HANDLE_R
    cu.bevel_resolution = 4
    cu.use_fill_caps = True
    o = _part("Oven Handle", cu, Matrix.Translation((0, DOOR_FRONT + 0.003, HANDLE_Z)), parent=door)
    return kit.paint(o, "Chrome")


def _hob(body):
    bm = bmesh.new()
    size = HOB_HI - HOB_LO
    _box(bm, -size / 2, size / 2)
    o = _part("Oven Hob", _mesh("Oven Hob", bm), Matrix.Translation((HOB_LO + HOB_HI) / 2), parent=body)
    kit.mod(o, "BEVEL", width=0.002, segments=2, limit_method="ANGLE")
    return kit.paint(o, "Black")


def _burners(hob):
    """One burner (a steel base, a black cap: an inset top face pulled up), mirrored on X and Y about the hob."""
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=24, radius1=BURNER_R, radius2=BURNER_R, depth=BURNER_H)
    top = next(f for f in bm.faces if f.normal.z > 0.5)
    bmesh.ops.inset_region(bm, faces=[top], thickness=0.012, depth=0.0)
    r = bmesh.ops.extrude_face_region(bm, geom=[top])
    bmesh.ops.delete(bm, geom=[top], context="FACES")
    bmesh.ops.translate(bm, vec=(0, 0, 0.008), verts=[v for v in r["geom"] if isinstance(v, bmesh.types.BMVert)])
    cap = next(f for f in r["geom"] if isinstance(f, bmesh.types.BMFace) and f.normal.z > 0.5)
    cap.material_index = 1
    centre = (HOB_LO + HOB_HI) / 2
    at = Vector((centre.x + BURNER_AT.x, centre.y + BURNER_AT.y, HOB_HI.z + BURNER_H / 2))
    o = _part("Oven Burners", _mesh("Oven Burners", bm), Matrix.Translation(at), parent=hob, smooth=30)
    kit.paint(o, "Steel", "Black")
    m = kit.mod(o, "MIRROR", mirror_object=hob)
    m.use_axis = (True, True, False)
    return o


def _plinth(body):
    bm = bmesh.new()
    size = PLINTH_HI - PLINTH_LO
    _box(bm, -size / 2, size / 2)
    o = _part("Oven Plinth", _mesh("Oven Plinth", bm), Matrix.Translation((PLINTH_LO + PLINTH_HI) / 2), parent=body)
    kit.mod(o, "BEVEL", width=0.003, segments=2, limit_method="ANGLE")
    return kit.paint(o, "Black")


def _enamel():
    return kit.material("Oven Enamel", colour=(0.86, 0.77, 0.56), roughness=0.3)


def _glass():
    return kit.material("Oven Glass", colour=(0.02, 0.025, 0.03), roughness=0.05)


def _oven(stage):
    """The oven as it is at the end of page `stage`: 3 the mirrored half box, 4 the panel's loop and slant, 5 bevel
    weights and the Weight bevel, 6 the Angle bevel, 7 the door, 8 its window, 9 knobs, 10 the handle, 11 the hob
    and burners, 12 the plinth."""
    def build():
        _WORLD.clear()
        body = _body(stage)
        if stage >= 7:
            door = _door(stage, body)
        if stage >= 9:
            _knobs(body)
        if stage >= 10:
            _handle(door)
        if stage >= 11:
            _burners(_hob(body))
        if stage >= 12:
            _plinth(body)
        return body
    return kit.put("Oven", build)


# -- the reference drawing --------------------------------------------------------------------------------------------
def _rounded(x0, x1, z0, z1, top=0.0, bottom=0.0):
    """A rectangle with rounded corners, in the drawing's coordinates (metres from its middle); z is height above
    the floor."""
    def arc(cx, cz, r, a0, a1):
        if r <= 0:
            return [(cx, cz)]
        n = max(2, round(r * 50))            # (each segment is a pass over the whole sheet: few for small corners)
        return [(cx + r * math.cos(a0 + (a1 - a0) * k / n), cz + r * math.sin(a0 + (a1 - a0) * k / n))
                for k in range(n + 1)]
    z0, z1 = z0 - SHEET_Z, z1 - SHEET_Z
    return (arc(x1 - bottom, z0 + bottom, bottom, -math.pi / 2, 0) + arc(x1 - top, z1 - top, top, 0, math.pi / 2)
            + arc(x0 + top, z1 - top, top, math.pi / 2, math.pi)
            + arc(x0 + bottom, z0 + bottom, bottom, math.pi, 3 * math.pi / 2))


def _drawing():
    c = kit.Canvas(SHEET_W, SHEET_H, px_per_m=400)
    ink, chrome, dark = (0.10, 0.25, 0.60), (0.62, 0.64, 0.68), (0.22, 0.22, 0.24)
    c.line([(-SHEET_W / 2, -SHEET_Z), (SHEET_W / 2, -SHEET_Z)], width=0.006, colour=(0.2, 0.2, 0.2))   # the floor
    body = _rounded(-HX, HX, PLINTH, H, top=ROUND, bottom=SMALL)
    door = _rounded(-DOOR_W / 2, DOOR_W / 2, *DOOR_Z, top=SMALL, bottom=SMALL)
    w = DOOR_W / 2 - WINDOW_INSET
    window = _rounded(-w, w, DOOR_Z[0] + WINDOW_INSET, DOOR_Z[1] - WINDOW_INSET, top=SMALL, bottom=SMALL)
    plinth = _rounded(PLINTH_LO.x, PLINTH_HI.x, 0, PLINTH)
    hob = _rounded(HOB_LO.x, HOB_HI.x, H, H + HOB_T)
    c.fill(plinth, dark)
    c.fill(body, (0.93, 0.87, 0.74))
    c.fill(door, (0.97, 0.93, 0.84))
    c.fill(window, (0.30, 0.33, 0.38))
    c.fill(hob, dark)
    for i in (-1, 1):
        c.fill(_rounded(i * BURNER_AT.x - BURNER_R, i * BURNER_AT.x + BURNER_R, H + HOB_T, H + HOB_T + BURNER_H),
               chrome)
        c.fill(_rounded(i * BURNER_AT.x - BURNER_R + 0.012, i * BURNER_AT.x + BURNER_R - 0.012, H + HOB_T + BURNER_H,
                        H + HOB_T + BURNER_H + 0.008), dark)
    c.grid(0.1, colour=(0.70, 0.79, 0.92), width=0.003)       # 10 cm squares, over the shapes so sizes read off
    for shape in (body, door, window, plinth):
        c.line(shape, width=0.004, colour=ink, closed=True)
    c.line([(-HX, PANEL_Z - SHEET_Z), (HX, PANEL_Z - SHEET_Z)], width=0.003, colour=ink)     # the edge loop
    for k in range(KNOBS):
        x = (k - (KNOBS - 1) / 2) * KNOB_STEP
        c.circle((x, (PANEL_Z + H) / 2 - SHEET_Z), KNOB_R, width=0.003, colour=ink, fill=dark)
    bar = _rounded(-HANDLE_X - HANDLE_R, HANDLE_X + HANDLE_R, HANDLE_Z - HANDLE_R, HANDLE_Z + HANDLE_R,
                   top=HANDLE_R, bottom=HANDLE_R)
    c.fill(bar, chrome)
    c.line(bar, width=0.002, colour=ink, closed=True)
    return c


def _reference(rebuild=True):
    """The drawing as a reference image standing behind the oven, facing the front view (Numpad 1)."""
    o = bpy.data.objects.get(REFERENCE)
    if o is not None and not rebuild:
        return o
    if o is not None and kit.mine(o):
        kit.remove_tree(o)                  # (its image goes with it: a fresh one is drawn)
    img = _drawing().image(REFERENCE)
    loc = _base() @ Vector((0, BODY_BACK + 0.025, SHEET_Z))
    o = kit.reference(REFERENCE, img, SHEET_H, location=loc)
    o.empty_image_depth = "DEFAULT"         # in front of the kitchen's back wall, behind the oven
    return o


def _save_reference():
    """The page's button: the drawing as a PNG to load by hand (the scene is left as it is)."""
    o = bpy.data.objects.get(REFERENCE)
    mine = o is not None and kit.mine(o) and isinstance(o.data, bpy.types.Image)
    kit.save_image(o.data if mine else _drawing().image(REFERENCE), "oven_front.png")


def page(stage):
    def do():
        if stage == 2:
            kit.show(_reference())       # (framed; a reference cannot be clicked, so it is not left selected)
            kit.say("The drawing stands where the oven goes, in the References collection. Press Numpad 1 to look "
                    "at it from the front.")
            return
        _reference(rebuild=False)
        kit.show(_oven(stage))
    return do


def final():
    o = kit.need("Oven", lambda: _oven(12))
    return [o] + [bpy.data.objects[n] for n in OBJECTS[1:] if n in bpy.data.objects]


def _bounds(objs):
    """kit.bounds, but a curve's box from the object itself: Blender 5.3 gives an evaluated curve object a
    bounding box far bigger than its shape."""
    lo, hi = kit.bounds([o for o in objs if o.type != "CURVE"])
    for o in objs:
        if o.type == "CURVE":
            for c in o.bound_box:
                w = o.matrix_world @ Vector(c)
                lo, hi = Vector(map(min, lo, w)), Vector(map(max, hi, w))
    return lo, hi


def check():
    o = bpy.data.objects["Oven"]
    parts = [bpy.data.objects[n] for n in OBJECTS]
    assert [m.type for m in o.modifiers] == ["MIRROR", "BEVEL", "BEVEL"], [m.type for m in o.modifiers]
    mirror, weight, angle = o.modifiers
    assert mirror.use_clip and tuple(mirror.use_axis) == (True, False, False)
    assert weight.limit_method == "WEIGHT" and abs(weight.width - ROUND) < 1e-6
    assert angle.limit_method == "ANGLE" and angle.width < weight.width
    assert min(v.co.x for v in o.data.vertices) > -1e-5, "the body's mesh is the right half only"
    bw = o.data.attributes.get("bevel_weight_edge")
    assert bw is not None and 4 <= sum(1 for d in bw.data if d.value > 0.5) <= 8
    lo, hi = _bounds(parts)
    size = hi - lo
    assert abs(size.x - W) < 0.005 and 0.60 < size.y < 0.68 and H < size.z < H + 0.04, size
    assert abs(lo.z) < 1e-4, lo.z
    door = bpy.data.objects["Oven Door"]
    assert [m.name for m in door.data.materials] == ["Oven Enamel", "Oven Glass"]
    assert sum(1 for p in door.data.polygons if p.material_index == 1) == 1          # one window pane
    assert len(door.data.polygons) == 6 + 4 + 4                                       # box, inset rim, recess sides
    knobs = bpy.data.objects["Oven Knobs"]
    assert knobs.modifiers[0].type == "ARRAY" and knobs.modifiers[0].count == KNOBS
    handle = bpy.data.objects["Oven Handle"]
    assert handle.type == "CURVE" and handle.data.bevel_depth > 0 and handle.parent == door
    burners = bpy.data.objects["Oven Burners"]
    m = burners.modifiers[0]
    assert m.type == "MIRROR" and tuple(m.use_axis)[:2] == (True, True) and m.mirror_object.name == "Oven Hob"
    blo, bhi = kit.bounds([burners])
    assert bhi.x - blo.x > 0.3 and bhi.y - blo.y > 0.3                               # four burners, not one
    plo, phi = kit.bounds([bpy.data.objects["Oven Plinth"]])
    assert abs(plo.z) < 1e-4 and abs(phi.z - PLINTH) < 1e-4
    ref = bpy.data.objects.get(REFERENCE)
    assert ref is not None and ref.empty_display_type == "IMAGE" and ref.data is not None


PAGES = [
    dict(title="What you will make",
         goal="A freestanding cooker, 60 cm wide, 60 cm deep and 90 cm tall, in cream enamel with knobs, a windowed "
              "door, a chrome handle and four burners. You model only the right half; a Mirror modifier makes the "
              "left.",
         steps=["Keep your kitchen scene if you made one: the oven goes against the back wall, beside the "
                "refrigerator's corner.",
                "Or start a new file (Ctrl + N > General) and delete the cube: click it, press X and pick Delete.",
                "The pieces go in a collection called Kitchen. If there is none, right-click in the Outliner (top "
                "right) > New Collection.",
                "Double-click the new collection, type Kitchen and press Enter. Click it, so new objects go there.",
                "Hover over the 3D view to look around: middle mouse drag orbits, Shift + middle mouse drag pans and "
                "the mouse wheel zooms.",
                "Numpad 1, 3 and 7 show the front, right side and top views. Numpad . zooms to the selected object."],
         keys=[("Ctrl + N", "new file menu"), ("Click", "select"), ("X", "delete menu"),
               ("Right-click", "context menu"), ("Double-click", "(Outliner) rename"), ("Enter", "confirm"),
               ("Middle mouse drag", "orbit the view"), ("Shift + middle mouse drag", "pan the view"),
               ("Mouse wheel", "zoom in and out"), ("Numpad 1 / 3 / 7", "front / right side / top view"),
               ("Numpad .", "zoom to the selection"), ("Ctrl + Z", "undo")],
         note="On every page, Do It for Me jumps to the end of that page, so you can start anywhere. An object of "
              "yours with the same name is kept (renamed and hidden). Ctrl + Z undoes a Do It for Me."),
    dict(title="A reference drawing",
         goal="Work from a front view on 10 cm squares. It shows the body, the line between control panel and door, "
              "the knobs, window, handle, burners and plinth.",
         steps=["Click Save the Reference Image below. It saves the drawing as a PNG in your LayfigureTutorials folder "
                "(References) and copies its path.",
                "Hover over the 3D view, press Numpad 1 (front view), then Shift + A > Image > Reference. In the file "
                "browser, click the path field at the top, press Ctrl + V (paste) and Enter.",
                "Click the blue button at the bottom right to load it. Press F2, name it Oven Reference, then press "
                "M > References (+ New Collection if there is none).",
                "In the sidebar (N) > Item tab: Location X -0.75, Y 1.985, Z 0.5; Rotation X 90, Y 0, Z 0.",
                "Properties editor > Object Data tab (the last tab for an empty): Size 1.2, Depth Default, Opacity "
                "ticked at 0.6.",
                "Under Show In, tick Orthographic (the flat views) and Perspective; untick Only Axis Aligned. Object "
                "tab (the orange square) > Visibility: untick Selectable."],
         keys=[("Numpad 1", "front view"), ("Shift + A", "add menu"), ("Ctrl + V", "paste the path"),
               ("Enter", "confirm"), ("F2", "rename"), ("M", "move to a collection"), ("N", "sidebar on and off"),
               ("Alt + Z", "X-ray on and off")],
         note="Depth Default draws the drawing where it stands, so the model covers it. Press Alt + Z (X-ray) to see "
              "it through the model while you match edges.",
         actions=[("Save the Reference Image", "IMAGE_DATA", _save_reference)],
         do=page(2)),
    dict(title="Block it out, then half of it",
         goal="A cooker is the same on both sides. Block out the body, delete its left half and let a Mirror "
              "modifier show it, so every change on the right appears on the left.",
         steps=["Press Shift + A > Mesh > Cube, then F2: Oven. Item tab: Location X -0.75, Y 1.675, Z 0.49; "
                "Dimensions X 0.6, Y 0.57, Z 0.82. Press Ctrl + A > Scale.",
                "Material tab (the red sphere): New, name it Oven Enamel and give it a cream Base Color.",
                "Press Tab (Edit Mode). Hover over the top front edge (it runs left to right), press Ctrl + R and "
                "click, then right-click: a loop down the middle.",
                "Press Numpad 1 (front view), Alt + Z (X-ray) and 1 (vertex select). Drag a box around the vertices "
                "left of the middle line, not the ones on it.",
                "Press X > Vertices to delete them, then Tab.",
                "Modifier tab (the blue wrench) > Add Modifier > Generate > Mirror. Axis X is on already; tick "
                "Clipping (it keeps the middle points on the mirror line). The left half is back."],
         keys=[("Shift + A", "add menu"), ("F2", "rename"), ("Ctrl + A", "apply menu: Scale"),
               ("Tab", "Edit Mode on and off"), ("Ctrl + R", "loop cut"), ("Click", "place the loop"),
               ("Right-click", "keep the loop in the middle"), ("Numpad 1", "front view"),
               ("Alt + Z", "X-ray on and off"), ("1", "vertex select"), ("Drag", "box select"),
               ("X", "delete menu")],
         note="The mirror plane runs through the object's origin (the orange dot): cut the box at its origin, and do "
              "not move the mesh off it.",
         do=page(3)),
    dict(title="An edge loop holds the panel",
         goal="The control panel above the door leans back. An edge loop at the panel's lower edge holds the slant "
              "to the panel alone; without it, the whole front would tilt.",
         steps=["Press Tab. Hover over an upright front edge, press Ctrl + R and click, then right-click: a loop "
                "around the middle.",
                "Press G (move), Z, type 0.29 and press Enter: the loop moves up to 78 cm, the drawing's line between "
                "door and panel.",
                "Press 2 for edge select. Click the top front edge (from the middle line to the right corner).",
                "Press G, Y, type 0.05 and press Enter: the top of the panel moves back 5 cm.",
                "Press Numpad 3 (side view) to see the slant, then Tab."],
         keys=[("Tab", "Edit Mode on and off"), ("Ctrl + R", "loop cut"), ("Click", "place the loop; select"),
               ("Right-click", "keep the loop in the middle"), ("G", "move"),
               ("Z / Y", "(while moving) only along that axis"), ("Enter", "confirm"), ("2", "edge select"),
               ("Numpad 3", "side view")],
         note="Edge loops are where a shape is allowed to bend. Put them where the real object changes direction, "
              "like the panel's lower edge here.",
         do=page(4)),
    dict(title="Bevel weights: round the edges you choose",
         goal="A cooker's side corners are well rounded, but its front panels are not. Give the chosen edges a bevel "
              "weight (a value from 0 to 1 that marks them) and let a Bevel modifier round only those.",
         steps=["Press Tab, then 2 for edge select. Click the top edge along the right side (front to back).",
                "Shift + click the front right corner's two edges (upright, and the slanted one above it) and the "
                "back right corner's two.",
                "Press Ctrl + E (the Edge menu) > Edge Bevel Weight, type 1 and press Enter. Press Tab.",
                "Add Modifier > Generate > Bevel: Amount 0.03 m, Segments 4, Limit Method Weight.",
                "Only those five edges round, 3 cm, and their mirror images too."],
         keys=[("Tab", "Edit Mode on and off"), ("2", "edge select"), ("Click", "select"),
               ("Shift + click", "add to the selection"), ("Ctrl + E", "edge menu: Edge Bevel Weight"),
               ("Enter", "confirm")],
         note="A weight between 0 and 1 gives that share of the Amount: 0.5 makes a 1.5 cm round.",
         do=page(5)),
    dict(title="A small bevel for every other edge",
         goal="Real edges are never razor sharp. A second, tiny Bevel limited by Angle catches a line of light on "
              "every remaining corner.",
         steps=["Add Modifier > Generate > Bevel again. It goes below the first one.",
                "Set Amount 0.004 m, Segments 2 and Limit Method Angle (30°).",
                "Open its Shading panel and tick Harden Normals: it keeps the flat faces looking flat once the oven "
                "is shaded smooth.",
                "Open the Object menu (in the header, the bar along the top of the 3D view) > Shade Smooth. The big "
                "rounds are smooth, the panels flat, and every edge has a soft highlight."],
         keys=[("Ctrl + Z", "undo")],
         note="The Weight bevel comes first in the stack, so the small one also rounds the edges where the big "
              "rounds meet the panels.",
         do=page(6)),
    dict(title="The oven door",
         goal="The door is a part of its own, 3 cm thick, in front of the body's lower front. It shows as a separate "
              "piece with its own edges.",
         steps=["Press Shift + A > Mesh > Cube, then F2: Oven Door. Location X -0.75, Y 1.373, Z 0.44; Dimensions "
                "X 0.57, Y 0.03, Z 0.64. Press Ctrl + A > Scale.",
                "Material tab: click the sphere button left of New and pick Oven Enamel.",
                "Add Modifier > Generate > Bevel: Amount 0.004 m, Segments 2, Limit Method Angle. In its Shading "
                "panel, tick Harden Normals.",
                "Object menu > Shade Smooth.",
                "Parent it to the oven: click the door, Shift + click the oven body, then press Ctrl + P > Object."],
         keys=[("Shift + A", "add menu"), ("F2", "rename"), ("Ctrl + A", "apply menu: Scale"), ("Click", "select"),
               ("Shift + click", "add to the selection"), ("Ctrl + P", "parent to the last one clicked")],
         note="The door stands 2 mm off the body. Two faces in exactly the same place flicker in the viewport "
              "(z-fighting), so parts that touch get a hair of space or overlap a little.",
         do=page(7)),
    dict(title="A window: inset and extrude",
         goal="The window is the door's front face, inset to leave a frame, then pushed in. Inset then extrude is "
              "how most panels, buttons and recesses are made.",
         steps=["Click the door, press Tab, then 3 for face select, and click its front face.",
                "Press I (inset), move the mouse inwards, type 0.07 and press Enter: a 7 cm frame.",
                "Press E (extrude), type -0.008 and press Enter: the minus pushes the middle 8 mm into the door.",
                "Material tab: click + (right of the list) for a second slot, then New. Name it Oven Glass: Base "
                "Color almost black, Roughness 0.05.",
                "Click Assign: the pushed-in face is still selected. Press Tab."],
         keys=[("Click", "select"), ("Tab", "Edit Mode on and off"), ("3", "face select"), ("I", "inset"),
               ("Enter", "confirm"), ("E", "extrude"), ("Right-click", "cancel"), ("Ctrl + Z", "undo"),
               ("A", "select all"), ("M", "(Edit Mode) merge menu")],
         note="If you press E and cancel with a right-click, the new face stays on top of the old one. Press "
              "Ctrl + Z, or select all (A) and press M > By Distance to merge the doubles.",
         do=page(8)),
    dict(title="Knobs in a row: Array",
         goal="One knob, square to the slanted panel, and an Array modifier that repeats it five times, 10 cm apart: "
              "for four burners and the oven.",
         steps=["Press Shift + A > Mesh > Cylinder: Vertices 24, Radius 0.02, Depth 0.02 (in the panel at the bottom "
                "left). F2: Oven Knobs.",
                "Item tab: Location X -0.95, Y 1.408, Z 0.843; Rotation X 67.4, so it faces out of the panel.",
                "Press Tab, 3, and click the knob's front face. Press I, 0.004, Enter; then E, 0.008, Enter; then "
                "S, X, 0.2, Enter: a grip across the front. Press Tab.",
                "Add Modifier > Generate > Array (Legacy): Count 5. Untick Relative Offset, tick Constant Offset, "
                "and set Distance X 0.1, Y 0, Z 0.",
                "Add a Bevel modifier (Amount 0.0015 m, Segments 2, Angle). Object menu > Shade Auto Smooth.",
                "Material: New, Black. Parent the knobs to the oven (click, Shift + click the oven, Ctrl + P > "
                "Object)."],
         keys=[("Shift + A", "add menu"), ("F2", "rename"), ("Tab", "Edit Mode on and off"), ("3", "face select"),
               ("Click", "select"), ("I", "inset"), ("Enter", "confirm"), ("E", "extrude"), ("S", "scale"),
               ("X", "(while scaling) along X only"), ("Shift + click", "add to the selection"),
               ("Ctrl + P", "parent")],
         note="The Array offsets in the object's own axes. The knob is turned about X only, so its X axis still runs "
              "along the panel and the copies stay on it.",
         do=page(9)),
    dict(title="A handle from a curve",
         goal="A chrome bar handle across the top of the door, made from a Bézier curve. Two points with their "
              "handles pulled forward make the bow; a round Bevel gives it thickness.",
         steps=["Press Shift + A > Curve > Bézier, then F2: Oven Handle. Location X -0.75, Y 1.361, Z 0.725, Rotation "
                "0: it lies flat, touching the door.",
                "Press Tab, then Numpad 7 (top view). Click the left point (its middle dot). In the sidebar's Item "
                "tab, with Local pressed, set Control Point X -0.22, Y 0, Z 0.",
                "Click the right point: X 0.22, Y 0, Z 0.",
                "Click the tip of the left point's inner handle (the one pointing to the middle): Vertex X -0.22, "
                "Y -0.06, Z 0. The right point's inner handle: X 0.22, Y -0.06, Z 0.",
                "Press Tab. Object Data tab (the curve icon) > Geometry > Bevel: Round, Depth 0.01 m, Resolution 4, "
                "tick Fill Caps.",
                "Material: New, Chrome (Metallic 1, Roughness 0.06). Parent the handle to the door (click, Shift + "
                "click the door, Ctrl + P > Object)."],
         keys=[("Shift + A", "add menu"), ("F2", "rename"), ("Tab", "edit the curve"), ("Numpad 7", "top view"),
               ("Click", "select a point"), ("Shift + click", "add to the selection"), ("Ctrl + P", "parent"),
               ("G", "move")],
         note="The curve stays editable: in Edit Mode, move a point or a handle (G) and the bar follows.",
         do=page(10)),
    dict(title="The hob and four burners",
         goal="A black hob plate on top, and one burner mirrored on two axes about the hob's centre: four burners "
              "that always stay symmetrical.",
         steps=["Press Shift + A > Mesh > Cube, then F2: Oven Hob. Location X -0.75, Y 1.70, Z 0.904; Dimensions "
                "X 0.52, Y 0.48, Z 0.008. Press Ctrl + A > Scale.",
                "Material: Black. Add a Bevel modifier (0.002 m, 2 segments, Angle). Parent it to the oven (Ctrl + P "
                "> Object).",
                "Press Shift + A > Mesh > Cylinder: Vertices 24, Radius 0.045, Depth 0.012. F2: Oven Burners. "
                "Location X -0.63, Y 1.81, Z 0.914.",
                "Press Tab, 3, and click the top face. Press I, 0.012, Enter, then E, 0.008, Enter: the cap.",
                "Material tab: New, Steel (Metallic 1, Roughness 0.25). Click + for a second slot, pick Black and "
                "click Assign for the cap. Press Tab, then Object menu > Shade Auto Smooth.",
                "Add Modifier > Generate > Mirror: tick Y as well as X, Mirror Object Oven Hob: four burners. Parent "
                "the burners to the hob."],
         keys=[("Shift + A", "add menu"), ("F2", "rename"), ("Ctrl + A", "apply menu: Scale"), ("Ctrl + P", "parent"),
               ("Tab", "Edit Mode on and off"), ("3", "face select"), ("Click", "select"), ("I", "inset"),
               ("Enter", "confirm"), ("E", "extrude"), ("G", "move")],
         note="With a Mirror Object, the mirror planes go through that object's origin instead of this one's. Move "
              "the burner (G) and all four move together; move the hob and they follow it.",
         do=page(11)),
    dict(title="The plinth",
         goal="The body stands on a black plinth set 3 cm back, so a shadow line runs under the oven. Without it, "
              "the oven looks like a block sitting on the floor.",
         steps=["Press Shift + A > Mesh > Cube, then F2: Oven Plinth. Location X -0.75, Y 1.68, Z 0.04; Dimensions "
                "X 0.56, Y 0.52, Z 0.08. Press Ctrl + A > Scale.",
                "Material: Black. Add a Bevel modifier (Amount 0.003 m, Segments 2, Angle). Parent it to the oven "
                "(Ctrl + P > Object).",
                "Press Numpad 1 and Alt + Z (X-ray): the plinth's bottom is on the floor line, and its top meets the "
                "body 8 cm up."],
         keys=[("Shift + A", "add menu"), ("F2", "rename"), ("Ctrl + A", "apply menu: Scale"), ("Ctrl + P", "parent"),
               ("Numpad 1", "front view"), ("Alt + Z", "X-ray on and off")],
         note="Want feet instead of a plinth? Mirror one short cylinder on X and Y, with the oven as Mirror Object, "
              "as with the burners: one foot makes four.",
         do=page(12)),
    dict(title="Finished",
         goal="That is the oven: half a body mirrored, rounded where you chose with bevel weights, and softened "
              "everywhere else. The door, knobs, handle, hob and plinth each show a technique.",
         steps=["Press Z > Material Preview to see the enamel, chrome and glass.",
                "Click the oven body and look at its modifier stack: Mirror, Bevel (Weight), Bevel (Angle). Switch "
                "each off with its screen icon to see what it does.",
                "Try a variation: a red or black enamel, or a taller panel (move the loop and the knobs).",
                "Or add a second oven door beside the first, for a range cooker twice as wide."],
         keys=[("Shift + A", "add menu"), ("Ctrl + A", "apply menu: Scale"), ("Ctrl + R", "loop cut"),
               ("Ctrl + E", "edge menu: Edge Bevel Weight"), ("I", "inset"), ("E", "extrude"), ("G", "move"),
               ("Alt + Z", "X-ray on and off"), ("Ctrl + P", "parent"), ("Z", "shading menu")],
         note="Move the whole oven by its body: the door, knobs, handle, hob, burners and plinth are its children."),
]
