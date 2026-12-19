"""Dining chairs: one chair modelled with modifiers only, then three linked duplicates round the table.

Teaches: half a mesh and the Mirror modifier (Clipping); Solidify, Bevel and Subdivision Surface together (bevels as
support loops); tapering with scale; a curved backrest bent with Simple Deform (scale and rotation applied first);
a cutter drawn by tracing a reference, and a Boolean (Difference) that cuts a heart out of the backrest;
spindles from one cylinder and an Array; parenting; Alt + D linked duplicates turned round the 3D cursor, and what
linked duplicates share.
"""
import math

import bmesh
import bpy
from mathutils import Matrix, Vector

from . import kit, layout

KEY = "kitchen_chair"
TITLE = "Dining chairs"
OBJECTS = ["Dining Chair", "Dining Chair Legs", "Dining Chair Back", "Dining Chair Spindles", "Dining Chair Heart",
           "Dining Chair 2", "Dining Chair 3", "Dining Chair 4"]
PARTS = ["Legs", "Back", "Spindles", "Heart"]          # each "Dining Chair <part>", a child of the seat
COPIES = 3                                             # Dining Chair 2, 3 and 4
HEART_DRAWING = "Dining Chair Heart Drawing"

# all in metres, in the chair's own space: the origin on the floor under the seat's middle, the front towards +Y
SEAT_TOP, SEAT_THICK = 0.46, 0.035
SEAT_HALF = 0.22                     # 44 cm wide at the front, 44 cm deep
SEAT_BACK_HALF = 0.20                # 40 cm wide at the back
SEAT_CORNER = 0.06                   # the front corners' rounding
LEG = 0.036                          # the legs' thickness at the top
TAPER = 0.75                         # ... and at the floor, as a share of it
FRONT_LEG = (0.185, 0.17)            # x, y of the right front leg (Mirror makes the left one)
BACK_LEG = (0.175, -0.17)
LEG_TOP, POST_TOP = 0.43, 0.90       # the front legs reach into the seat; the back legs rise as the back posts
BOARD_HALF, BOARD_H = 0.19, 0.13     # the backrest board: 38 x 13 cm
BOARD_Z = 0.815                      # its middle
BOARD_CUTS = 12
BEND = 30.0                          # Simple Deform angle, degrees
BOARD_THICK = 0.022
BOARD_Y = BACK_LEG[1] - (1 - math.cos(math.radians(BEND) / 2)) * 2 * BOARD_HALF / math.radians(BEND)  # (its ends
#                                      bend forward onto the posts, so its middle stands this far back: -0.195)
SPINDLE_R, SPINDLE_GAP = 0.008, 0.07
SPINDLE_Z0, SPINDLE_Z1 = SEAT_TOP - 0.01, BOARD_Z - BOARD_H / 2 + 0.01
HEART_W = 0.09
HEART_POINTS = 24
HEART_DEPTH = 0.12


def _name(part, k=1):
    return ("Dining Chair" if k == 1 else f"Dining Chair {k}") + (f" {part}" if part else "")


# -- the parts ---------------------------------------------------------------------------------------------------
def _seat_mesh():
    """The right half of the seat: a plane, narrower at the back, its front corner rounded (a vertex bevel)."""
    bm = bmesh.new()
    vs = [bm.verts.new(c) for c in ((0, -SEAT_HALF, SEAT_TOP), (SEAT_BACK_HALF, -SEAT_HALF, SEAT_TOP),
                                    (SEAT_HALF, SEAT_HALF, SEAT_TOP), (0, SEAT_HALF, SEAT_TOP))]
    bm.faces.new(vs)
    bmesh.ops.bevel(bm, geom=[vs[2]], offset=SEAT_CORNER, segments=4, profile=0.5, affect="VERTICES",
                    clamp_overlap=True)
    return bm


def _post(bm, cx, cy, top):
    """A square leg from the floor up to `top`, LEG thick at the top and TAPER times that at the floor."""
    rings = []
    for z, h in ((0.0, LEG * TAPER / 2), (top, LEG / 2)):
        rings.append([bm.verts.new((cx + sx * h, cy + sy * h, z)) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
    bottom, upper = rings
    bm.faces.new(list(reversed(bottom)))
    bm.faces.new(upper)
    for i in range(4):
        j = (i + 1) % 4
        bm.faces.new((bottom[i], bottom[j], upper[j], upper[i]))


def _legs_mesh():
    bm = bmesh.new()
    _post(bm, *FRONT_LEG, LEG_TOP)
    _post(bm, *BACK_LEG, POST_TOP)
    return bm


def _board_mesh():
    """The backrest board, upright and flat: 38 x 13 cm, cut into BOARD_CUTS + 1 strips so that it can bend."""
    bm = bmesh.new()
    n = BOARD_CUTS + 1
    cols = [[bm.verts.new((-BOARD_HALF + 2 * BOARD_HALF * i / n, 0, z)) for z in (-BOARD_H / 2, BOARD_H / 2)]
            for i in range(n + 1)]
    for (a, b), (c, d) in zip(cols, cols[1:]):
        bm.faces.new((a, c, d, b))          # facing -Y, like a plane stood up with R, X, 90
    return bm


def _heart_points():
    """The heart's outline (x, z) round its middle, HEART_W wide: HEART_POINTS points evenly spaced along it, from
    the dip at the top round the right side to the tip and up the left side (clockwise in the front view)."""
    def at(t):
        return (16 * math.sin(t) ** 3, 13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t))
    dense = [at(math.pi * i / 400) for i in range(401)]           # the right half, dip to tip
    run = [0.0]
    for (x0, z0), (x1, z1) in zip(dense, dense[1:]):
        run.append(run[-1] + math.hypot(x1 - x0, z1 - z0))
    half = HEART_POINTS // 2
    right = []
    for k in range(half + 1):
        want, i = run[-1] * k / half, 0
        while i < len(run) - 2 and run[i + 1] < want:
            i += 1
        f = (want - run[i]) / max(run[i + 1] - run[i], 1e-9)
        (x0, z0), (x1, z1) = dense[i], dense[i + 1]
        right.append((x0 + f * (x1 - x0), z0 + f * (z1 - z0)))
    right[0], right[-1] = (0.0, right[0][1]), (0.0, right[-1][1])
    pts = right + [(-x, z) for x, z in reversed(right[1:-1])]
    s = HEART_W / 32
    lo, hi = min(z for _x, z in pts), max(z for _x, z in pts)
    return [(x * s, (z - (lo + hi) / 2) * s) for x, z in pts]


def _heart_mesh():
    """The cutter: the heart's outline filled and pushed out HEART_DEPTH, straddling the board (a closed mesh)."""
    bm = bmesh.new()
    vs = [bm.verts.new((x, -HEART_DEPTH / 2, z)) for x, z in _heart_points()]
    face = bm.faces.new(vs)
    r = bmesh.ops.extrude_face_region(bm, geom=[face])
    bmesh.ops.translate(bm, vec=(0, HEART_DEPTH, 0), verts=[v for v in r["geom"] if isinstance(v, bmesh.types.BMVert)])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return bm


def _cylinder():
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=12, radius1=SPINDLE_R, radius2=SPINDLE_R,
                          depth=SPINDLE_Z1 - SPINDLE_Z0)
    return bm


def _seat_builder(stage):
    """The whole chair as it is at the end of page `stage` (the seat, with the other parts as its children)."""
    def build():
        coll = kit.collection("Kitchen")
        seat = kit.mesh_object("Dining Chair", _seat_mesh(), coll)
        layout.place(seat, layout.KITCHEN, "Dining Chair")
        kit.mod(seat, "MIRROR", use_axis=(True, False, False), use_clip=True, use_mirror_merge=True)
        if stage >= 3:
            kit.mod(seat, "SOLIDIFY", thickness=SEAT_THICK, offset=-1.0, use_even_offset=True)
            kit.mod(seat, "BEVEL", width=0.006, segments=2, limit_method="ANGLE")
            kit.mod(seat, "SUBSURF", levels=2, render_levels=2)
            kit.shade(seat, True)
        if stage >= 4:
            legs = kit.put(_name("Legs"), lambda: kit.mesh_object(_name("Legs"), _legs_mesh(), coll, parent=seat))
            kit.mod(legs, "MIRROR", use_axis=(True, False, False))
            kit.mod(legs, "BEVEL", width=0.004, segments=2, limit_method="ANGLE", harden_normals=True)
            kit.shade(legs, True)
        if stage >= 5:
            back = kit.put(_name("Back"), lambda: kit.mesh_object(_name("Back"), _board_mesh(), coll,
                                                                  location=(0, BOARD_Y, BOARD_Z), parent=seat))
            if stage >= 6:
                kit.mod(back, "SIMPLE_DEFORM", deform_method="BEND", deform_axis="Z", angle=math.radians(BEND))
            kit.mod(back, "SOLIDIFY", thickness=BOARD_THICK, offset=0.0, use_even_offset=True)
        if stage >= 7:
            heart = kit.put(_name("Heart"), lambda: kit.mesh_object(_name("Heart"), _heart_mesh(), kit.utilities(),
                                                                    location=(0, BOARD_Y, BOARD_Z), parent=seat))
            heart.display_type = "WIRE"
            heart.hide_render = True
        if stage >= 8:
            kit.mod(back, "BOOLEAN", operation="DIFFERENCE", operand_type="OBJECT", object=heart, solver="EXACT")
            kit.mod(back, "BEVEL", width=0.003, segments=2, limit_method="ANGLE", harden_normals=True)
            kit.shade(back, True)
        if stage >= 9:
            sp = kit.put(_name("Spindles"), lambda: kit.mesh_object(
                _name("Spindles"), _cylinder(), coll, parent=seat,
                location=(-SPINDLE_GAP, BOARD_Y + 0.002, (SPINDLE_Z0 + SPINDLE_Z1) / 2), smooth=30))
            kit.mod(sp, "ARRAY", count=3, use_relative_offset=False, use_constant_offset=True,
                    constant_offset_displace=(SPINDLE_GAP, 0, 0))
        if stage >= 10:
            kit.paint(seat, "Light Wood")
            for part in ("Legs", "Back", "Spindles"):
                kit.paint(bpy.data.objects[_name(part)], "Cream")
        return seat
    return build


def _tree(seat):
    """The seat and its parts, keyed by part ('' for the seat)."""
    out = {"": seat}
    for c in seat.children:
        for part in PARTS:
            if c.name.endswith(" " + part):
                out[part] = c
    return out


def _spot(k):
    """Where chair k (1 to 4) stands: the front chair's spot turned (k - 1) quarter turns round the table."""
    tx, ty, _tz, _t = layout.KITCHEN["Dining Table"]
    x, y, z, turn = layout.KITCHEN["Dining Chair"]
    a = math.radians(90 * (k - 1))
    dx, dy = x - tx, y - ty
    return (tx + dx * math.cos(a) - dy * math.sin(a), ty + dx * math.sin(a) + dy * math.cos(a), z), \
        math.radians(turn + 90 * (k - 1))


def _copy_builder(seat, k):
    """Chair k as Alt + D makes it: new objects sharing the first chair's meshes, the cutter and parents remapped."""
    def build():
        tree = _tree(seat)
        new = {}
        for part, o in tree.items():
            c = o.copy()                  # (a copy shares the mesh: a linked duplicate; modifiers are its own)
            c.name = _name(part, k)
            for coll in o.users_collection:
                coll.objects.link(c)
            new[part] = kit.tag(c)
        for part, c in new.items():
            if part:
                c.parent = new[""]
            for m in c.modifiers:
                if m.type == "BOOLEAN" and m.object is not None and "Heart" in new:
                    m.object = new["Heart"]
        loc, turn = _spot(k)
        new[""].location = loc
        new[""].rotation_euler = (0, 0, turn)
        return new[""]
    return build


def _remove_copies():
    """Before the copies' page our copies of an older chair would no longer match it: take them away (only ours)."""
    for k in range(2, COPIES + 2):
        o = bpy.data.objects.get(_name("", k))
        if o is not None and kit.mine(o):
            kit.remove_tree(o)


def page(stage):
    def do():
        seat = kit.put("Dining Chair", _seat_builder(stage))
        if stage < 11:
            _remove_copies()
        shown = {2: seat, 3: seat, 4: "Legs", 5: "Back", 6: "Back", 7: "Heart", 8: "Back", 9: "Spindles"}.get(stage)
        if stage >= 11:
            copies = [kit.put(_name("", k), _copy_builder(seat, k)) for k in range(2, COPIES + 2)]
            kit.show(seat, *copies)
        elif shown is seat or shown is None:
            kit.show(seat, mode="EDIT" if stage == 2 else None)     # (page 2 ends in Edit Mode, the half shaped)
        else:
            kit.show(bpy.data.objects[_name(shown)])
    return do


def final():
    seat = kit.need("Dining Chair", _seat_builder(11))
    return [seat] + [kit.need(_name("", k), _copy_builder(seat, k)) for k in range(2, COPIES + 2)]


# -- the heart drawing ----------------------------------------------------------------------------------------------
def _heart_image():
    c = kit.Canvas(0.2, 0.2, px_per_m=4000)
    c.grid(0.01, width=0.0003)
    c.line([(0, -0.1), (0, 0.1)], width=0.0004, colour=(0.80, 0.25, 0.25))
    pts = _heart_points()
    c.fill(pts, colour=(0.93, 0.80, 0.82))
    c.line(pts, width=0.0008, closed=True)
    for p in pts:
        c.circle(p, 0.0012, width=0.0003, colour=(0.85, 0.30, 0.15), fill=(0.85, 0.30, 0.15))
    c.circle(pts[0], 0.0024, width=0.0005, colour=(0.10, 0.25, 0.60))           # where to start
    return c.image(HEART_DRAWING)


def show_heart_drawing():
    """The heart as a reference image, standing in front of the first chair's backrest (front view, Numpad 1)."""
    seat = bpy.data.objects.get("Dining Chair")
    m = seat.matrix_world if seat is not None else Matrix.LocRotScale(Vector(_spot(1)[0]), None, None)
    where = m @ Vector((0, BOARD_Y - 0.15, BOARD_Z))
    kit.reference(HEART_DRAWING, _heart_image(), 0.2, location=where)
    kit.say("The heart stands in front of the backrest: press Numpad 1. Its squares are 1 cm; start at the blue "
            "ring (the dip at the top) and click the red dots in turn, all the way round.")


# -- the check ------------------------------------------------------------------------------------------------------
def check():
    seat = bpy.data.objects["Dining Chair"]
    tree = _tree(seat)
    types = {p: [m.type for m in tree[p].modifiers] for p in tree}
    assert types[""] == ["MIRROR", "SOLIDIFY", "BEVEL", "SUBSURF"], types
    assert types["Legs"] == ["MIRROR", "BEVEL"], types
    assert types["Back"] == ["SIMPLE_DEFORM", "SOLIDIFY", "BOOLEAN", "BEVEL"], types
    assert types["Spindles"] == ["ARRAY"] and tree["Spindles"].modifiers[0].count == 3, types
    assert tree["Back"].modifiers["Boolean"].object == tree["Heart"]
    assert tree["Heart"].hide_render and tree["Heart"].display_type == "WIRE"
    # the heart goes right through: a closed board with one hole has Euler characteristic 0 (a box has 2)
    dg = bpy.context.evaluated_depsgraph_get()
    ev = tree["Back"].evaluated_get(dg)
    me = ev.to_mesh()
    euler = len(me.vertices) - len(me.edges) + len(me.polygons)
    ev.to_mesh_clear()
    assert euler == 0, f"the backrest should have one hole through it (Euler characteristic {euler})"
    # one chair, its real size, standing on the floor
    parts = [tree[p] for p in ("", "Legs", "Back", "Spindles")]
    lo, hi = kit.bounds(parts)
    assert abs(lo.z) < 1e-3 and abs(hi.z - POST_TOP) < 0.005, (lo.z, hi.z)
    assert 0.43 < hi.x - lo.x < 0.46 and 0.42 < hi.y - lo.y < 0.46, hi - lo
    slo, shi = kit.bounds([seat])
    assert abs(shi.z - SEAT_TOP) < 0.003 and abs(slo.z - (SEAT_TOP - SEAT_THICK)) < 0.003, (slo.z, shi.z)
    llo, lhi = kit.bounds([tree["Legs"]])
    assert lhi.z > slo.z and llo.z < 1e-3, "the legs reach from the floor into the seat"
    blo, bhi = kit.bounds([tree["Back"]])
    plo, phi = kit.bounds([tree["Spindles"]])
    assert plo.z < shi.z and phi.z > blo.z, "the spindles go from the seat into the backrest"
    # four chairs, linked duplicates, round the table and facing it
    tx, ty, _z, _t = layout.KITCHEN["Dining Table"]
    for k in range(1, COPIES + 2):
        c = bpy.data.objects[_name("", k)]
        ct = _tree(c)
        assert sorted(ct) == sorted([""] + PARTS), (c.name, sorted(ct))
        for p in ("", "Legs", "Back", "Spindles", "Heart"):
            assert ct[p].data == tree[p].data, f"{ct[p].name} should share its mesh with {tree[p].name}"
        assert ct["Back"].modifiers["Boolean"].object == ct["Heart"], c.name
        to_table = Vector((tx, ty, 0)) - Vector((c.location.x, c.location.y, 0))
        assert abs(to_table.length - 0.8) < 0.01, (c.name, to_table.length)
        front = c.matrix_world.to_3x3() @ Vector((0, 1, 0))
        assert front.dot(to_table.normalized()) > 0.999, f"{c.name} should face the table"
        assert [s.material.name for s in c.material_slots] == ["Light Wood"]


_CX, _CY, _CZ, _CT = layout.KITCHEN["Dining Chair"]
_TX, _TY, _TZ, _TT = layout.KITCHEN["Dining Table"]
_DIP = _heart_points()[0][1]          # the heart's dip, above the board's middle

PAGES = [
    dict(title="What you will make",
         goal="A country kitchen chair with a curved backrest, a heart cut out and three spindles, then four of them "
              "round the table. You model half a seat, two legs and a flat board, and modifiers mirror, thicken, "
              "round, bend and cut them.",
         steps=["Press Ctrl + N > General (File > New > General) for a new file, or keep your kitchen. The first "
                f"chair stands in front of the table, at X {_CX}, Y {_CY}.",
                "Click the default cube, if there is one, press X (delete) and click Delete.",
                "Look around: middle mouse drag to orbit, Shift + middle mouse drag to pan, mouse wheel to zoom. "
                "Numpad . zooms in on what is selected.",
                "The chair faces +Y, towards the table. Numpad 1 (front view) looks at its back, Numpad 3 from the "
                "side, Numpad 7 from above."],
         keys=[("Ctrl + N", "new file"), ("Click", "select"), ("X", "delete"), ("Middle mouse drag", "orbit the view"),
               ("Shift + middle mouse drag", "pan the view"), ("Mouse wheel", "zoom"),
               ("Numpad .", "zoom to the selection"), ("Numpad 1", "front view"),
               ("Numpad 3", "side view"), ("Numpad 7", "top view"), ("Ctrl + Z", "undo")],
         note="On every page, Do It for Me jumps to the end of that page, so you can start anywhere. An object of "
              "yours with the same name is kept (renamed and hidden). Ctrl + Z undoes a Do It for Me."),
    dict(title="Half a seat and a Mirror",
         goal="A chair is the same on both sides, so you model only its right half and the Mirror modifier makes "
              "the left. Start with the seat: a flat plane, 44 cm square, at seat height (46 cm).",
         steps=[f"Press Shift + A (add menu) > Mesh > Plane. In the sidebar (N), Item tab, set Location X {_CX}, "
                f"Y {_CY}, Z 0. Press F2 (rename), type Dining Chair, Enter.",
                "Press Tab (Edit Mode on and off). Press S (scale), type 0.22, Enter: the 2 m plane is now 44 cm. "
                "Then G (move), Z (only up and down), 0.46, Enter.",
                "Press Numpad 7 (top view: the chair's front is at the top). Hover over the top edge and press "
                "Ctrl + R (loop cut): the yellow line runs up the middle. Click, then right-click so it stays there.",
                "Press 1 (vertex select). Press B (box select) and drag round the two points on the left edge. "
                "Press X > Vertices: half a plane is left.",
                "In the Modifier tab (the blue wrench), click Add Modifier > Generate > Mirror. Axis X is on. Tick "
                "Clipping, so points on the middle line stay on it.",
                "Click the bottom right corner (the back) and press G, X, -0.02, Enter: 4 cm narrower at the back. "
                "Click the top right corner, press Ctrl + Shift + B (bevel vertices), 0.06, Enter. In the Bevel "
                "panel, set Segments 4."],
         keys=[("Shift + A", "add menu"), ("N", "sidebar on and off"), ("F2", "rename"), ("Enter", "confirm"),
               ("Tab", "Edit Mode on and off"), ("S", "scale"), ("G", "move"), ("Z", "(while moving) only up and down"),
               ("Numpad 7", "top view"), ("Ctrl + R", "loop cut"), ("Click", "select / confirm"),
               ("Right-click", "(loop cut) keep it centred"), ("1", "vertex select"), ("B", "box select"),
               ("Drag", "draw the box"), ("X", "delete menu; (while moving) along X"),
               ("Ctrl + Shift + B", "bevel vertices")],
         note="Mirror reflects across the object's origin (the orange dot), so it must sit on the middle line. If "
              "the mirrored half lands off to one side, put the 3D cursor on the middle line and use Object > Set "
              "Origin > Origin to 3D Cursor.",
         mode="EDIT",
         do=page(2)),
    dict(title="Thickness, soft edges, smooth finish",
         goal="Three more modifiers, in this order, make the flat half a solid seat with soft edges. Solidify gives "
              "it thickness, Bevel rounds its edges, Subdivision Surface smooths it.",
         steps=["Press Tab for Object Mode. Add Modifier > Generate > Solidify: Thickness 0.035 m, Offset -1 (it "
                "grows down from the top), tick Even Thickness.",
                "Add Modifier > Generate > Bevel: Amount 0.006 m, Segments 2, Limit Method Angle.",
                "Hover over the 3D view and press Ctrl + 2 (Add Modifier > Generate > Subdivision Surface): Levels "
                "Viewport 2, Render 2.",
                "Right-click the seat > Shade Smooth."],
         keys=[("Tab", "Object Mode"), ("Ctrl + 2", "add Subdivision Surface, level 2"),
               ("Right-click", "object menu")],
         note="The Bevel's narrow faces along every edge hold the shape: Subdivision rounds them and leaves the seat "
              "flat. Without them it turns into a soft cushion. Try Bevel Amount 0.002 and 0.02 to see.",
         do=page(3)),
    dict(title="The legs",
         goal="Model one front leg and one back leg on the right; the Mirror makes the other two. The back legs go "
              "on up past the seat to hold the backrest, and every leg is a little thinner at the floor.",
         steps=["Click the seat and press Shift + S (snap menu) > Cursor to Selected: the 3D cursor goes to the "
                "chair's middle, on the floor. Press Shift + A > Mesh > Cube, then F2: Dining Chair Legs.",
                "Press Tab, then S, 0.018, Enter: a 3.6 cm cube. Then G, Z, 0.018, Enter: it stands on the floor.",
                "Press Numpad 1 and Alt + Z (X-ray: select through the mesh). Press B, drag round the top four points "
                "and press G, Z, 0.394, Enter: 43 cm tall, its top 5 mm into the seat.",
                "Box select (B) the bottom four points and press S, 0.75, Enter: the taper. Then A, G, X, 0.185, "
                "Enter and G, Y, 0.17, Enter: the right front leg.",
                "The back leg: A, Shift + D (duplicate), Y, -0.34, Enter, then G, X, -0.01, Enter. Press Numpad 3 "
                "(side view), box select only its top four points and press G, Z, 0.47, Enter: it reaches 90 cm.",
                "Press Tab. Add a Mirror, then a Bevel (Amount 0.004 m, Segments 2, Limit Method Angle; under "
                "Shading, tick Harden Normals: flat sides shade flat). Right-click > Shade Smooth."],
         keys=[("Click", "select"), ("Shift + S", "snap menu"), ("Shift + A", "add menu"), ("F2", "rename"),
               ("Tab", "Edit Mode on and off"), ("S", "scale"), ("Enter", "confirm"), ("G", "move"),
               ("Z", "(while moving) only up and down"), ("Numpad 1", "front view"), ("Alt + Z", "X-ray on and off"),
               ("B", "box select"), ("Drag", "draw the box"), ("A", "select all"), ("X", "(while moving) along X"),
               ("Y", "(while moving) along Y"), ("Shift + D", "duplicate"), ("Numpad 3", "side view"),
               ("Right-click", "object menu")],
         note="A leg that narrows towards the floor makes a chair look lighter and better made, and it is only its "
              "bottom scaled.",
         do=page(4)),
    dict(title="The backrest board",
         goal="The backrest is a board 38 cm wide and 13 cm tall between the tops of the back legs. Make it flat "
              "first, with plenty of cuts across it: a mesh can only bend where it has edges.",
         steps=["Press Shift + A > Mesh > Plane, then F2: Dining Chair Back. In the sidebar (N), set Location "
                f"X {_CX}, Y {_CY + BOARD_Y:.3f}, Z {BOARD_Z}; Rotation X 90; Scale X {BOARD_HALF}, "
                f"Y {BOARD_H / 2}.",
                "Press Ctrl + A > Rotation & Scale (Object > Apply > Rotation & Scale). The board keeps its size and "
                "place, but its rotation becomes 0 and its scale 1.",
                "Press Tab. Hover over the board's top edge and press Ctrl + R: the yellow line runs up and down. "
                "Click, then right-click.",
                f"In the Loop Cut and Slide panel (bottom left), set Number of Cuts to {BOARD_CUTS}. Press Tab.",
                "Add Modifier > Generate > Solidify: Thickness 0.022 m, Offset 0 (it grows both ways)."],
         keys=[("Shift + A", "add menu"), ("F2", "rename"), ("N", "sidebar on and off"), ("Ctrl + A", "apply menu"),
               ("Tab", "Edit Mode on and off"), ("Ctrl + R", "loop cut"), ("Click", "confirm"),
               ("Right-click", "(loop cut) keep it centred")],
         note="Modifiers work in the object's own axes and size. Unapplied, the board would bend round the wrong "
              "axis, and unevenly. Check the sidebar: Rotation 0, 0, 0 and Scale 1, 1, 1.",
         do=page(5)),
    dict(title="Bend it: Simple Deform",
         goal="A curved backrest holds your back. Simple Deform bends the board round its middle, so its ends come "
              "forward onto the back legs.",
         steps=["With the board selected, click Add Modifier > Deform > Simple Deform.",
                "In its header, click the small down arrow > Move to First: the board bends first, then gets its "
                "thickness.",
                f"Click Bend. Set Axis Z and Angle {BEND:.0f}.",
                "Look from above (Numpad 7): the ends now come 2.5 cm forward, into the tops of the back legs."],
         keys=[("Numpad 7", "top view")],
         note="Simple Deform bends round the object's origin, so the middle of the board stays put and the ends "
              "move. That is why the board's origin is in its middle.",
         do=page(6)),
    dict(title="Draw a heart",
         goal="The heart is cut out with a second object, a cutter: a heart-shaped block that goes right through "
              "the board. Trace its outline from a drawing, then fill it and give it depth, so it is closed all round.",
         steps=["Click Show the Heart Drawing (below) and press Numpad 1 (front view). Click the board and press "
                "Shift + S > Cursor to Selected.",
                "Press Shift + A > Mesh > Plane, then F2: Dining Chair Heart. Press Tab, A, then M (merge) > At "
                "Center.",
                f"Press G, Z, {_DIP:.3f}, Enter: the point sits on the blue ring at the top of the heart.",
                "Ctrl + right-click each red dot in turn: round the right side, down to the point and up the left "
                f"side ({HEART_POINTS - 1} clicks). Then press A and F (fill): the outline fills.",
                f"Press E (extrude), Y, {HEART_DEPTH}, Enter for depth. Then A and G, Y, {-HEART_DEPTH / 2}, "
                "Enter: it now goes right through the board.",
                "Press Tab. In Object properties (the orange square) > Viewport Display, set Display As: Wire. Under "
                "Visibility, untick Renders: it is a tool, not part of the chair."],
         keys=[("Click", "select"), ("Numpad 1", "front view"), ("Shift + S", "snap menu"), ("Shift + A", "add menu"),
               ("F2", "rename"), ("Tab", "Edit Mode on and off"), ("A", "select all"), ("M", "merge menu"),
               ("G", "move"), ("Z", "(while moving) only up and down"), ("Enter", "confirm"),
               ("Ctrl + right-click", "add a point, joined on"), ("F", "fill"), ("E", "extrude"),
               ("Y", "(while moving) along Y"), ("Ctrl + Z", "undo")],
         note="Clicked in the wrong place? Ctrl + Z takes back the last click.",
         actions=[("Show the Heart Drawing", "IMAGE_REFERENCE", show_heart_drawing)],
         do=page(7)),
    dict(title="Cut it out: Boolean",
         goal="The Boolean modifier takes the cutter's shape away from the board: Difference leaves a heart-shaped "
              "hole. A Bevel after it softens the board's edges and the edges of the hole.",
         steps=["Click the board (Dining Chair Back). Add Modifier > Generate > Boolean. It goes below the Solidify, "
                "which it needs: a flat plane has no inside to cut.",
                "Choose Difference and Operand Type Object. Click the Object field and pick Dining Chair Heart. "
                "Solver: Exact.",
                "Add Modifier > Generate > Bevel: Amount 0.003 m, Segments 2, Limit Method Angle; under Shading, "
                "tick Harden Normals.",
                "Right-click the board > Shade Smooth.",
                "Click the heart and press G: the hole follows it. Right-click to cancel."],
         keys=[("Click", "select"), ("Right-click", "object menu; cancel a move"), ("G", "move")],
         note="No hole? The cutter must reach right through the board and be closed. In its Edit Mode, Select > "
              "Select All by Trait > Non Manifold: it selects any open edges.",
         do=page(8)),
    dict(title="Spindles",
         goal="Three round spindles between the seat and the board. Make one cylinder and let an Array repeat it.",
         steps=["Press Shift + A > Mesh > Cylinder. In the panel at the bottom left, set Vertices 12, Radius 0.008 m, "
                f"Depth {SPINDLE_Z1 - SPINDLE_Z0:.2f} m. Press F2: Dining Chair Spindles.",
                f"In the sidebar (N), set Location X {_CX - SPINDLE_GAP:.2f}, Y {_CY + BOARD_Y + 0.002:.3f}, "
                f"Z {(SPINDLE_Z0 + SPINDLE_Z1) / 2:.3f}: the left spindle, from inside the seat up into the board.",
                "Add Modifier > Generate > Array (Legacy), not the newer Array above it. Set Count 3. Untick "
                f"Relative Offset, tick Constant Offset and set its Distance X to {SPINDLE_GAP} m.",
                "Right-click the spindles > Shade Smooth.",
                "Press Tab, A, then Ctrl + E (edge menu) > Set Sharpness by Angle (Angle 30). Press Tab.",
                "The edges round the ends are now marked sharp, so the sides shade round and the ends stay flat."],
         keys=[("Shift + A", "add menu"), ("F2", "rename"), ("N", "sidebar on and off"),
               ("Right-click", "object menu"), ("Tab", "Edit Mode on and off"), ("A", "select all"),
               ("Ctrl + E", "(Edit Mode) edge menu")],
         note="Relative Offset counts in the object's own widths, Constant Offset in metres.",
         do=page(9)),
    dict(title="Paint, and one chair",
         goal="A wooden seat on a cream painted frame. Then make the seat the parent of the other parts, so the "
              "chair moves, turns and copies as one.",
         steps=["Click the seat. In the Material tab (the red sphere), click New, name it Light Wood and give it a "
                "light brown Base Color.",
                "Click the legs: New, name it Cream, an off-white.",
                "Click the board, then the spindles, and give each Cream (the sphere button left of New).",
                "In the Outliner, click the legs, then Ctrl + click the board, the spindles, the heart and, last, "
                "the seat (so it is the active one).",
                "Hover over the 3D view and press Ctrl + P (parent) > Object.",
                "Click the seat and press R (rotate), Z, 45: the whole chair turns. Right-click to cancel."],
         keys=[("Click", "select"), ("Ctrl + click", "(Outliner) add to the selection"),
               ("Ctrl + P", "parent to the active object"), ("R", "rotate"),
               ("Z", "(while rotating) round the vertical"), ("Right-click", "cancel")],
         note="Do It for Me makes every part a child of the seat as it makes it, which is why its Outliner lists "
              "them under Dining Chair.",
         do=page(10)),
    dict(title="Four chairs round the table: Alt + D",
         goal="Three more chairs, each a quarter turn further round the table and facing it. Alt + D makes linked "
              "duplicates: new chairs that share the first chair's meshes.",
         steps=[f"Put the 3D cursor in the table's middle: sidebar (N) > View tab > 3D Cursor X {_TX}, Y {_TY}, Z 0. "
                "Or click the table and press Shift + S > Cursor to Selected.",
                "Hover over the 3D view and press . (period) for the pivot menu. Pick 3D Cursor: things now turn "
                "round the cursor.",
                "In the Outliner, right-click Dining Chair > Select Hierarchy: the seat and all its parts.",
                "Press Alt + D (linked duplicate), then right-click so the copy stays where it is. Press R, Z, 90, "
                "Enter: the copy swings round to the right side of the table, facing it.",
                "Twice more: Alt + D, right-click, R, Z, 90, Enter. Rename the three new seats Dining Chair 2, 3 and "
                "4 (double-click a name in the Outliner).",
                "Press . (period) > Median Point to put the pivot back."],
         keys=[("N", "sidebar on and off"), ("Shift + S", "snap menu"), (".", "pivot menu"),
               ("Right-click", "(Outliner) menu; cancel a move"), ("Alt + D", "linked duplicate"), ("R", "rotate"),
               ("Z", "(while rotating) round the vertical"), ("Enter", "confirm"),
               ("Double-click", "(Outliner) rename")],
         note="The copies' parts get names like Dining Chair Legs.001; Do It for Me calls them Dining Chair 2 Legs "
              "and so on.",
         do=page(11)),
    dict(title="Linked or not: what Alt + D shares",
         goal="The four chairs share their meshes: change the shape of one and all four change. Their modifiers, "
              "materials' slots and places are each their own.",
         steps=["Click one chair's seat, press Tab and move a point of it (G): every seat changes the same way. "
                "Press Ctrl + Z to undo.",
                "In the Object Data tab (the green triangle), the number beside the mesh's name is how many objects "
                "use it (4). Clicking it gives this chair a mesh of its own.",
                "Change a modifier instead, say the seat's Bevel Amount: only that chair changes. Modifiers belong "
                "to the object, not to its mesh.",
                "Shift + D makes a full copy instead: a new mesh that you can change on its own."],
         keys=[("Shift + A", "add menu"), ("Tab", "Edit Mode on and off"), ("G", "move"), ("Ctrl + R", "loop cut"),
               ("Ctrl + A", "apply menu"), ("Ctrl + P", "parent to the active object"),
               ("Alt + D", "linked duplicate"), ("Shift + D", "full copy"), ("Alt + Z", "X-ray on and off"),
               ("Ctrl + Z", "undo")],
         note="Use Alt + D for things that should stay alike, like chairs, tiles or books: improve one and they all "
              "improve, and the file stays small."),
]
