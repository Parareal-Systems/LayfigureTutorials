"""2. A sofa, a rug and a coffee table for the study room.

Teaches: boxes sized with the Dimensions field and their scale applied; a loop cut moved with G and a face extruded
(the sofa's back); duplicating in Edit Mode (arms, legs, cushions); Subdivision Surface and why it needs support
loops; a Bevel modifier under Subdivision as the quick way to get them; parenting the parts and placing the whole
sofa; a vertex bevel and an inset for a rug with round corners and a border in a second material slot; Solidify
and Bevel for its thickness; a Mirror modifier, which mirrors about the object's origin (the classic pitfall).
"""
import math

import bmesh
import bpy

from . import kit, layout

KEY = "room_sofa"
TITLE = "2. A sofa, a rug and a coffee table"
OBJECTS = ["Sofa", "Sofa Arms", "Sofa Legs", "Sofa Seat Cushions", "Sofa Back Cushions", "Rug", "Coffee Table",
           "Coffee Table Leg"]
COLL = "Study Room"

# -- the sofa, built at the origin facing the front view (-Y), then moved to the left wall facing the room ----------
WIDTH, DEPTH = 1.6, 0.85
LEG_H = 0.08
SEAT_TOP = 0.36                       # the top of the base
BACK_Y = 0.245                        # the front of the back rest
BACK_TOP = 0.82
ARM = dict(loc=(0.71, -0.065, 0.49), dims=(0.18, 0.72, 0.28))
LEG = dict(loc=(0.68, -0.325, LEG_H / 2), radius=0.025)
SEAT = dict(loc=(0.31, -0.09, 0.43), dims=(0.6, 0.65, 0.15))
BACK = dict(loc=(0.31, 0.135, 0.69), dims=(0.6, 0.16, 0.36))
BACK_TILT = -10                       # degrees about X: the back cushions lean back
SUPPORT = 2.7                         # two loop cuts (at thirds), scaled out by this: 10 % in from each side
SOFA_TURN = 90                        # Rotation Z: its front (-Y) turns to face +X, into the room
PLACED = 6                            # the page that parents the parts and moves the sofa to the wall

# -- the rug and the coffee table, both in the middle of the room, long side along the sofa (Y) ---------------------
RUG_W, RUG_L = 1.3, 1.7
RUG_CORNER, RUG_BORDER, RUG_THICK = 0.15, 0.1, 0.01
TABLE_W, TABLE_L, TABLE_TOP, TOP_THICK = 0.55, 1.0, 0.42, 0.04
TLEG, TLEG_IN = 0.05, 0.05            # leg width; how far in from the table's edge
LAST = 11


def _coll():
    return kit.collection(COLL)


def _box(bm, loc, dims):
    return bmesh.ops.create_cube(bm, size=1.0, matrix=kit.matrix(loc, scale=dims))["verts"]


def _support(bm, loc, dims, factor=SUPPORT):
    """Support loops on a box: on each axis two loop cuts (at the thirds) scaled out by `factor`."""
    for axis in range(3):
        for side in (-1, 1):
            co, no = [0.0, 0.0, 0.0], [0.0, 0.0, 0.0]
            co[axis] = loc[axis] + side * dims[axis] / 6 * factor
            no[axis] = 1.0
            bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=co, plane_no=no)


def _spot(o):
    x, y, z, _turn = layout.ROOM["Sofa"]
    o.location = (x, y, z)
    o.rotation_euler = (0.0, 0.0, math.radians(SOFA_TURN))


def _sofa(stage):
    """The base: a box, a loop cut moved back, the back strip's top face extruded up; a bevel. From page 6 it
    stands against the left wall."""
    def build():
        bm = bmesh.new()
        h = SEAT_TOP - LEG_H
        _box(bm, (0, 0, LEG_H + h / 2), (WIDTH, DEPTH, h))
        bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(0, BACK_Y, 0),
                               plane_no=(0, 1, 0))
        bm.normal_update()
        top = next(f for f in bm.faces if f.normal.z > 0.5 and f.calc_center_median().y > BACK_Y)
        ext = bmesh.ops.extrude_face_region(bm, geom=[top])
        bmesh.ops.translate(bm, verts=[v for v in ext["geom"] if isinstance(v, bmesh.types.BMVert)],
                            vec=(0, 0, BACK_TOP - SEAT_TOP))
        bmesh.ops.delete(bm, geom=[top], context="FACES")
        o = kit.mesh_object("Sofa", bm, _coll())
        kit.paint(o, "Sage")
        kit.mod(o, "BEVEL", width=0.02, segments=3, limit_method="ANGLE", harden_normals=True)
        kit.shade(o, True)
        if stage >= PLACED:
            _spot(o)
        return o
    return kit.put("Sofa", build)


def _part(name, stage, make):
    """One of the sofa's parts, from make(bm) -> (location, material, modifiers(o)); parented to the base from
    page 6 on (so it moves with it)."""
    def build():
        bm = bmesh.new()
        loc, material, mods = make(bm)
        base = bpy.data.objects.get("Sofa") if stage >= PLACED else None
        o = kit.mesh_object(name, bm, _coll(), location=loc, parent=base)
        kit.paint(o, material)
        mods(o)
        return o
    return kit.put(name, build)


def _arms(stage):
    def make(bm):
        _box(bm, (0, 0, 0), ARM["dims"])                                   # (the cube's scale applied)
        _box(bm, (-2 * ARM["loc"][0], 0, 0), ARM["dims"])                  # Shift + D, X, -1.42
        return ARM["loc"], "Sage", lambda o: (
            kit.mod(o, "BEVEL", width=0.03, segments=3, limit_method="ANGLE", harden_normals=True),
            kit.shade(o, True))
    return _part("Sofa Arms", stage, make)


def _legs(stage):
    def make(bm):
        lx, ly = -2 * LEG["loc"][0], -2 * LEG["loc"][1]                   # Shift + D along X, then both along Y
        for dx, dy in ((0, 0), (lx, 0), (0, ly), (lx, ly)):
            bmesh.ops.create_cone(bm, cap_ends=True, segments=12, radius1=LEG["radius"], radius2=LEG["radius"],
                                  depth=LEG_H, matrix=kit.matrix((dx, dy, 0)))
        return LEG["loc"], "Dark Wood", lambda o: (
            kit.mod(o, "BEVEL", width=0.004, segments=2, limit_method="ANGLE", harden_normals=True),
            kit.shade(o, True))
    return _part("Sofa Legs", stage, make)


def _seat(stage):
    """Two seat cushions: a box with three pairs of support loops, Subdivision Surface level 2, duplicated in
    Edit Mode."""
    def make(bm):
        dims = SEAT["dims"]
        _box(bm, (0, 0, 0), dims)
        _support(bm, (0, 0, 0), dims)
        copy = bmesh.ops.duplicate(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:])["geom"]
        bmesh.ops.translate(bm, verts=[v for v in copy if isinstance(v, bmesh.types.BMVert)],
                            vec=(-2 * SEAT["loc"][0], 0, 0))
        return SEAT["loc"], "Sage", lambda o: (kit.mod(o, "SUBSURF", levels=2, render_levels=2), kit.shade(o, True))
    return _part("Sofa Seat Cushions", stage, make)


def _back(stage):
    """Two back cushions: plain boxes leaning back, rounded by a Bevel modifier under Subdivision Surface."""
    def make(bm):
        dims = BACK["dims"]
        _box(bm, (0, 0, 0), dims)
        _box(bm, (-2 * BACK["loc"][0], 0, 0), dims)
        bmesh.ops.rotate(bm, verts=bm.verts[:], cent=(0, 0, 0), matrix=kit.matrix(rotation=(math.radians(BACK_TILT),
                                                                                           0, 0)).to_3x3())
        return BACK["loc"], "Sage", lambda o: (
            kit.mod(o, "BEVEL", width=0.03, segments=1, limit_method="ANGLE"),
            kit.mod(o, "SUBSURF", levels=2, render_levels=2), kit.shade(o, True))
    return _part("Sofa Back Cushions", stage, make)


SOFA_PARTS = (("Sofa Arms", _arms, 3), ("Sofa Legs", _legs, 3), ("Sofa Seat Cushions", _seat, 4),
              ("Sofa Back Cushions", _back, 5))


def _whole_sofa(stage, change=()):
    """Everything of the sofa that exists after page `stage`; the pieces in `change` are built again."""
    base = _sofa(stage) if "Sofa" in change else kit.need("Sofa", lambda: _sofa(stage))
    for name, fn, first in SOFA_PARTS:
        if stage >= first:
            fn(stage) if name in change else kit.need(name, lambda fn=fn: fn(stage))
    return base


def _rug(stage):
    """A plane 1.3 x 1.7 m: its corners rounded (vertex bevel), inset for a border in a second colour; from page 8
    Solidify and a soft Bevel."""
    def build():
        bm = bmesh.new()
        bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=0.5, matrix=kit.matrix(scale=(RUG_W, RUG_L, 1)))
        bmesh.ops.bevel(bm, geom=bm.verts[:], offset=RUG_CORNER, offset_type="OFFSET", segments=6, profile=0.5,
                        affect="VERTICES")
        middle = bm.faces[:]
        border = bmesh.ops.inset_region(bm, faces=middle, thickness=RUG_BORDER, use_even_offset=True,
                                         use_boundary=True)["faces"]
        for f in border:
            f.material_index = 1
        o = kit.mesh_object("Rug", bm, _coll())
        layout.place(o, layout.ROOM, "Rug")
        kit.paint(o, "Cream", "Terracotta")
        if stage >= 8:
            kit.mod(o, "SOLIDIFY", thickness=RUG_THICK, offset=1.0)
            kit.mod(o, "BEVEL", width=0.003, segments=2, limit_method="ANGLE", harden_normals=True)
            kit.shade(o, True)
        return o
    return kit.put("Rug", build)


def _table(stage):
    """The table top (its origin on the floor, in the middle) and one leg; from page 10 the leg is mirrored on X
    and Y about its origin, which is the table's middle too."""
    def build():
        bm = bmesh.new()
        _box(bm, (0, 0, TABLE_TOP - TOP_THICK / 2), (TABLE_W, TABLE_L, TOP_THICK))
        o = kit.mesh_object("Coffee Table", bm, _coll())
        layout.place(o, layout.ROOM, "Coffee Table")
        kit.paint(o, "Wood")
        kit.mod(o, "BEVEL", width=0.008, segments=3, limit_method="ANGLE", harden_normals=True)
        kit.shade(o, True)
        _table_leg(o, stage)
        return o
    return kit.put("Coffee Table", build)


def _table_leg(top, stage):
    def build():
        bm = bmesh.new()
        h = TABLE_TOP - TOP_THICK
        _box(bm, (TABLE_W / 2 - TLEG_IN - TLEG / 2, -(TABLE_L / 2 - TLEG_IN - TLEG / 2), h / 2), (TLEG, TLEG, h))
        parented = stage >= 10                                       # (page 10 parents it to the top)
        o = kit.mesh_object("Coffee Table Leg", bm, _coll(), location=(0, 0, 0) if parented else top.location,
                            parent=top if parented else None)
        kit.paint(o, "Wood")
        if stage >= 10:
            kit.mod(o, "MIRROR", use_axis=(True, True, False))
            kit.mod(o, "BEVEL", width=0.004, segments=2, limit_method="ANGLE", harden_normals=True)
        kit.shade(o, True)
        return o
    return kit.put("Coffee Table Leg", build)


def coffee_table():
    """The finished coffee table (for the mug in part 3), built if it is missing."""
    return kit.need("Coffee Table", lambda: _table(LAST))


def page(stage):
    def do():
        change = {2: ("Sofa",), 3: ("Sofa Arms", "Sofa Legs"), 4: ("Sofa Seat Cushions",),
                  5: ("Sofa Back Cushions",), 6: ("Sofa",) + tuple(n for n, _f, _s in SOFA_PARTS)}.get(stage, ())
        base = _whole_sofa(min(stage, LAST), change)
        shown = base
        if 3 <= stage <= 5:
            shown = bpy.data.objects.get(change[0])
        if stage >= 7:
            rug = _rug(stage) if stage in (7, 8) else kit.need("Rug", lambda: _rug(stage))
            shown = rug
        if stage >= 9:
            shown = _table(stage) if stage in (9, 10) else kit.need("Coffee Table", lambda: _table(stage))
        if stage == LAST:
            shown = base
        kit.show(shown)
    return do


def final():
    base = _whole_sofa(LAST)
    return [base] + [bpy.data.objects.get(n) for n, _f, _s in SOFA_PARTS] + [
        kit.need("Rug", lambda: _rug(LAST)), coffee_table(), bpy.data.objects.get("Coffee Table Leg")]


def check():
    import bpy
    from mathutils import Vector
    sofa = bpy.data.objects["Sofa"]
    parts = [bpy.data.objects[n] for n, _f, _s in SOFA_PARTS]
    assert all(p.parent == sofa for p in parts), "every part of the sofa is parented to its base"
    lo, hi = kit.bounds([sofa] + parts)
    size = hi - lo
    assert abs(size.x - DEPTH) < 0.03 and abs(size.y - WIDTH) < 0.01, size       # turned: its depth is along X
    assert abs(lo.z) < 1e-3 and 0.82 < hi.z < 0.9, (lo.z, hi.z)                  # legs on the floor
    assert lo.x > -layout.ROOM_SIZE / 2 + 0.01, lo.x                              # not in the wall
    front = (sofa.matrix_world.to_3x3() @ Vector((0, -1, 0)))
    assert front.x > 0.99, front                                                  # it faces into the room
    seat = bpy.data.objects["Sofa Seat Cushions"]
    assert [m.type for m in seat.modifiers] == ["SUBSURF"]
    assert len(seat.data.vertices) == 2 * (4 ** 3 - 2 ** 3), len(seat.data.vertices)   # 2 loops a side, each axis
    back = bpy.data.objects["Sofa Back Cushions"]
    assert [m.type for m in back.modifiers] == ["BEVEL", "SUBSURF"]
    rug = bpy.data.objects["Rug"]
    assert [m.type for m in rug.modifiers] == ["SOLIDIFY", "BEVEL"]
    assert [m.name for m in rug.data.materials] == ["Cream", "Terracotta"]
    corners = 4 * 7                                                               # 6 segments: 7 points a corner
    assert len(rug.data.polygons) == corners + 1, len(rug.data.polygons)          # the middle and its border
    assert sum(p.material_index == 1 for p in rug.data.polygons) == corners
    lo, hi = kit.bounds([rug])
    assert abs(lo.z) < 1e-4 and abs(hi.z - RUG_THICK) < 1e-4 and abs((hi - lo).y - RUG_L) < 1e-3, (lo, hi)
    table, leg = bpy.data.objects["Coffee Table"], bpy.data.objects["Coffee Table Leg"]
    assert leg.parent == table and [m.type for m in leg.modifiers] == ["MIRROR", "BEVEL"]
    assert (leg.matrix_world.translation - table.matrix_world.translation).length < 1e-6, "its origin is the table's"
    lo, hi = kit.bounds([leg])
    assert abs(lo.z) < 1e-4 and abs((hi - lo).x - (TABLE_W - 2 * TLEG_IN)) < 1e-3, (lo, hi)    # four legs, floor up
    lo, hi = kit.bounds([table, leg])
    assert abs(hi.z - TABLE_TOP) < 1e-4 and abs((hi - lo).y - TABLE_L) < 1e-3, (lo, hi)


def _vec(t):
    return ", ".join(f"{c:g}" for c in t)


PAGES = [
    dict(title="What you will make",
         goal="Furniture for the study room: a two-seater sofa with soft cushions, a rug with round corners and a "
              "border, and a coffee table. On the way: soft shapes with Subdivision Surface, and repeated parts with "
              "duplicates and the Mirror modifier.",
         steps=["Keep the room from part 1, or start a new file: press Ctrl + N > General. Everything works without "
                "the room, and goes where it belongs in it.",
                "Delete the default cube if you have it: click it, press X (delete) > Delete.",
                "The sofa is built in the middle of the scene, facing you in the front view (Numpad 1). Page 6 moves "
                "it against the left wall.",
                "New to Blender? Part 1 shows the screen and the basic keys. In short: Tab switches between Object "
                "and Edit Mode; G, R and S move, rotate and scale.",
                "After G, R or S, press X, Y or Z to lock to that axis, and type a number for an exact amount."],
         keys=[("Ctrl + N", "new file"), ("X", "delete"), ("Numpad 1", "front view"), ("Tab", "Edit Mode on and off"),
               ("G / R / S", "move / rotate / scale"), ("X / Y / Z", "(after G, R or S) one axis"),
               ("Ctrl + Z", "undo")],
         note="On every page, Do It for Me jumps to the end of that page, so you can start anywhere. An object of "
              "yours with the same name is kept (renamed and hidden). Ctrl + Z undoes a Do It for Me."),
    dict(title="The sofa's base and back",
         goal="One box makes both the seat base and the back rest. A loop cut marks off a strip at the back, and that "
              "strip's top face is pulled up.",
         steps=["Press Shift + A (add menu) > Mesh > Cube. In the Add Cube panel (bottom left, or press F9): Size 1, "
                "Location 0, 0, 0. Press F2 and name it Sofa.",
                f"Press Tab (Edit Mode), then A (select all). Press S, X, {WIDTH:g}, Enter; S, Y, {DEPTH:g}, Enter; S, "
                f"Z, {SEAT_TOP - LEG_H:g}, Enter.",
                f"Press G, Z, {LEG_H + (SEAT_TOP - LEG_H) / 2:g}, Enter. The base is now {LEG_H * 100:g} cm off the "
                "floor, for the legs, and its origin stays on the floor, in the middle.",
                "Press Ctrl + R (loop cut) and hover over an edge that runs from front to back, such as the top edge "
                "of one end. The yellow line goes across the box. Click, then right-click to leave it in the middle.",
                f"The new loop is selected: press G, Y, {BACK_Y:g}, Enter (18 cm from the back). Press 3 (face "
                f"select), click the top face of the back strip, then E (extrude), {BACK_TOP - SEAT_TOP:g}, Enter: the "
                f"back rest, {BACK_TOP:g} m tall.",
                "Press Tab. Modifier tab (blue wrench) > Add Modifier > Generate > Bevel: Amount 0.02 m, Segments 3, "
                "Shading > Harden Normals. Object > Shade Smooth. Material tab: New, call it Sage, with a soft green "
                "Base Color."],
         keys=[("Shift + A", "add menu"), ("F9", "last action's settings"), ("F2", "rename"),
               ("Tab", "Edit Mode on and off"), ("A", "select all"), ("S", "scale"),
               ("X / Y / Z", "(while scaling or moving) one axis"), ("Enter", "confirm"), ("G", "move"),
               ("Ctrl + R", "loop cut"), ("Click", "place the cut"), ("Right-click", "leave it in the middle"),
               ("3", "face select"), ("E", "extrude")],
         note="After the click, a loop cut slides with the mouse; right-click skips the slide and leaves it in the "
              "middle. Then G and a typed value put it exactly where you want.",
         do=page(2)),
    dict(title="Arms and legs",
         goal="Two arms and four small legs. Model one of each, then duplicate it in Edit Mode, so the copies stay in "
              "the same object.",
         steps=[f"Press Shift + A > Mesh > Cube, Size 1, Location {_vec(ARM['loc'])}. In the sidebar (N), Item tab, "
                f"set Dimensions {_vec(ARM['dims'])}.",
                "Press Ctrl + A > Scale (apply the scale). Press F2 and name it Sofa Arms: the right arm, on the base "
                "and against the back.",
                f"Press Tab, A, then Shift + D (duplicate), X, {-2 * ARM['loc'][0]:g}, Enter: the left arm. Press Tab. "
                "Add a Bevel: Amount 0.03 m, Segments 3, Harden Normals; Shade Smooth.",
                f"Press Shift + A > Mesh > Cylinder. In the Add Cylinder panel: Vertices 12, Radius {LEG['radius']:g}, "
                f"Depth {LEG_H:g}, Location {_vec(LEG['loc'])}. Name it Sofa Legs (F2).",
                f"Press Tab, A, Shift + D, X, {-2 * LEG['loc'][0]:g}, Enter. Then A, Shift + D, Y, "
                f"{-2 * LEG['loc'][1]:g}, Enter: four legs. Press Tab. Bevel: Amount 0.004 m, Segments 2, Harden "
                "Normals; Shade Smooth.",
                "Materials: the arms share the base's Sage (pick it from the list beside New); the legs get a new "
                "one, Dark Wood."],
         keys=[("Shift + A", "add menu"), ("N", "sidebar"), ("Ctrl + A", "apply menu"), ("F2", "rename"),
               ("Tab", "Edit Mode on and off"), ("A", "select all"), ("Shift + D", "duplicate (then move it)"),
               ("X / Y", "(while moving) one axis"), ("Enter", "confirm")],
         note="Apply the scale (Ctrl + A > Scale) before adding modifiers. On a box still scaled to 0.18 x 0.72 x "
              "0.28, a 3 cm bevel would come out a different size on every side.",
         do=page(3)),
    dict(title="Seat cushions: Subdivision Surface and support loops",
         goal="Subdivision Surface makes a mesh soft by splitting every face and rounding the result. On a plain box "
              "it gives a blob; loops near the edges (support loops) hold the shape.",
         steps=[f"Press Shift + A > Mesh > Cube, Size 1, Location {_vec(SEAT['loc'])}. Sidebar (N) > Item: Dimensions "
                f"{_vec(SEAT['dims'])}. Press Ctrl + A > Scale, and name it Sofa Seat Cushions (F2).",
                "Press Ctrl + 2 (adds Subdivision Surface, level 2), then Object > Shade Smooth: a soft pebble, not a "
                "cushion.",
                "Press Tab. Press Ctrl + R over an edge running left to right and roll the mouse wheel once (2 cuts). "
                f"Click, then right-click. Press S, X, {SUPPORT:g}, Enter: the two loops move out near the ends.",
                f"Do the same over an edge running front to back (then S, Y, {SUPPORT:g}) and over an upright edge (S, "
                f"Z, {SUPPORT:g}). The cushion firms up with every pair.",
                f"Press A, then Shift + D, X, {-2 * SEAT['loc'][0]:g}, Enter: the second cushion. Press Tab. Material: "
                "Sage, picked from the list."],
         keys=[("Shift + A", "add menu"), ("N", "sidebar"), ("Ctrl + A", "apply menu"), ("F2", "rename"),
               ("Ctrl + 2", "Subdivision Surface, level 2"), ("Tab", "Edit Mode on and off"), ("Ctrl + R", "loop cut"),
               ("Mouse wheel", "(during a loop cut) more cuts"), ("Click", "place the cut"),
               ("Right-click", "leave it in the middle"), ("S", "scale"), ("X / Y / Z", "(while scaling) one axis"),
               ("Enter", "confirm"), ("A", "select all"), ("Shift + D", "duplicate")],
         note="The closer a support loop sits to an edge, the sharper that edge: scale by 2.9 for a tight seam, by 2 "
              "for a puffier cushion. If a subdivided shape pinches or goes soft, a missing support loop is nearly "
              "always why.",
         do=page(4)),
    dict(title="Back cushions: Bevel, then Subdivision",
         goal="The quick way to support loops: a Bevel modifier above Subdivision Surface adds them for you, on every "
              "edge. The back cushions also lean back a little.",
         steps=[f"Press Shift + A > Mesh > Cube, Size 1, Location {_vec(BACK['loc'])}. Sidebar > Item: Dimensions "
                f"{_vec(BACK['dims'])}. Press Ctrl + A > Scale, and name it Sofa Back Cushions (F2).",
                f"Press Tab, A, R, X, {BACK_TILT:g}, Enter: it leans back. If it tips forward, press Ctrl + Z and type "
                f"{-BACK_TILT:g}.",
                f"Press Shift + D, X, {-2 * BACK['loc'][0]:g}, Enter: the second one. Press Tab. Material: Sage.",
                "Add Modifier > Generate > Bevel: Amount 0.03 m, Segments 1.",
                "Add Modifier > Generate > Subdivision Surface: Levels Viewport 2, Render 2. Then Object > Shade "
                "Smooth.",
                "Drag Subdivision above Bevel by its grip (the dots at the right of its header) to see why the order "
                "matters. Then drag Bevel back on top."],
         keys=[("Shift + A", "add menu"), ("Ctrl + A", "apply menu"), ("F2", "rename"),
               ("Tab", "Edit Mode on and off"), ("A", "select all"), ("R", "rotate"),
               ("X", "(while rotating) about X"), ("Enter", "confirm"), ("Ctrl + Z", "undo"),
               ("Shift + D", "duplicate"), ("Drag", "reorder modifiers")],
         note="Modifiers run from the top down. Bevel then Subdivision gives a soft cushion with a clear shape; "
              "Subdivision first rounds the box into a blob, and the bevel can do little with it.",
         do=page(5)),
    dict(title="One sofa: parent the parts, move it to the wall",
         goal="Five objects make the sofa. Parent them to the base and the base carries them everywhere: move it "
              "against the left wall, facing into the room.",
         steps=["Click the arms. Shift + click the legs, the seat cushions and the back cushions.",
                "Shift + click the base (Sofa) last, so it is the active object (lighter orange).",
                "Press Ctrl + P (parent) > Object. Dotted lines from each part to the base show the parenting.",
                "Click the base alone. In the sidebar's Item tab (N): Location X -1.05, Y 0.15, Z 0; Rotation Z 90. "
                "Everything follows.",
                "Press Numpad 7 to look from the top: the sofa's back is just off the left wall."],
         keys=[("Click", "select"), ("Shift + click", "add to the selection"), ("Ctrl + P", "parent to active"),
               ("N", "sidebar"), ("Numpad 7", "top view"), ("Alt + P", "clear the parent")],
         note="Children keep their place relative to the parent, and you can still move one on its own. To free a "
              "child again, select it and press Alt + P (clear parent).",
         do=page(6)),
    dict(title="A rug: round corners and a border",
         goal="A rug starts as a plane. A vertex bevel rounds its corners; an inset makes a border, which gets a "
              "second colour from a second material slot.",
         steps=[f"Press Shift + A > Mesh > Plane, Size 1, Location {_vec(layout.ROOM['Rug'][:3])}. Name it Rug (F2).",
                f"Press Tab, A, then S, X, {RUG_W:g}, Enter and S, Y, {RUG_L:g}, Enter.",
                f"Press 1 (vertex select) and A. Press Ctrl + Shift + B (vertex bevel), type {RUG_CORNER:g}, roll the "
                "mouse wheel to 6 segments (or set Segments 6 in the panel), Enter. The corners are round.",
                f"Press 3 (face select), A, then I (inset), type {RUG_BORDER:g}, Enter: a 10 cm border all round. The "
                "middle face stays selected.",
                "Material tab: New, call it Cream. Click +, then New, and call it Terracotta.",
                "Press Ctrl + I (invert the selection) to select the border instead of the middle. Pick Terracotta, "
                "click Assign and press Tab."],
         keys=[("Shift + A", "add menu"), ("F2", "rename"), ("Tab", "Edit Mode on and off"), ("A", "select all"),
               ("S", "scale"), ("X / Y", "(while scaling) one axis"), ("Enter", "confirm"), ("1", "vertex select"),
               ("Ctrl + Shift + B", "bevel vertices"), ("Mouse wheel", "(during a bevel) segments"),
               ("3", "face select"), ("I", "inset"), ("Ctrl + I", "invert the selection"), ("Ctrl + B", "bevel edges")],
         note="Ctrl + B bevels edges; Ctrl + Shift + B bevels vertices, and on a flat shape that rounds a corner.",
         do=page(7)),
    dict(title="The rug's thickness",
         goal="A centimetre of thickness and softened edges, from two modifiers. The rug itself stays one flat face "
              "to edit.",
         steps=[f"Modifier tab (blue wrench) > Add Modifier > Generate > Solidify: Thickness {RUG_THICK:g} m, Offset 1 "
                "(it grows up from the floor).",
                "Add Modifier > Generate > Bevel: Amount 0.003 m, Segments 2, Shading > Harden Normals. Then Object > "
                "Shade Smooth.",
                "Press Z (shading menu) > Material Preview to see both colours."],
         keys=[("Z", "shading menu")],
         note="The rug's underside touches the floor's top. Two faces in the same place flicker (z-fighting) when you "
              "can see both; if a face of yours ever flickers, move one of the two by a millimetre.",
         do=page(8)),
    dict(title="Coffee table: the top and one leg",
         goal="The table top, and one leg whose origin is in the middle of the table. Where the origin is matters on "
              "the next page.",
         steps=[f"Press Shift + A > Mesh > Cube, Size 1, Location {_vec(layout.ROOM['Coffee Table'][:3])}: on the "
                "floor, in the middle of the rug. Name it Coffee Table (F2).",
                f"Press Tab, A, then S, X, {TABLE_W:g}, Enter and S, Z, {TOP_THICK:g}, Enter (it is already "
                f"{TABLE_L:g} m long). Then G, Z, {TABLE_TOP - TOP_THICK / 2:g}, Enter, and Tab.",
                "Add a Bevel: Amount 0.008 m, Segments 3, Harden Normals; Shade Smooth. Material: New, called Wood, a "
                "mid brown.",
                "With the table selected, press Shift + S (snap menu) > Cursor to Selected. The 3D cursor jumps to "
                "the table's origin, the middle of the table on the floor.",
                f"Press Shift + A > Mesh > Cube, Size 1: it appears at the cursor. Press Tab, A, then S, X, {TLEG:g}, "
                f"Enter; S, Y, {TLEG:g}, Enter; S, Z, {TABLE_TOP - TOP_THICK:g}, Enter.",
                f"Sidebar (N) > Item: click Local, then set Median X {TABLE_W / 2 - TLEG_IN - TLEG / 2:g}, Y "
                f"{-(TABLE_L / 2 - TLEG_IN - TLEG / 2):g}, Z {(TABLE_TOP - TOP_THICK) / 2:g}. The leg moves to the "
                "front right corner; its origin stays in the middle. Tab, and name it Coffee Table Leg."],
         keys=[("Shift + A", "add (at the 3D cursor)"), ("F2", "rename"), ("Tab", "Edit Mode on and off"),
               ("A", "select all"), ("S", "scale"), ("X / Y / Z", "(while scaling or moving) one axis"),
               ("Enter", "confirm"), ("G", "move"), ("Shift + S", "snap menu"), ("N", "sidebar")],
         note="In Edit Mode the sidebar's Item tab shows the middle (Median) of what is selected; type a new value to "
              "move it there exactly. Local measures from the object's origin, Global from the world's centre.",
         do=page(9)),
    dict(title="Mirror the leg",
         goal="A Mirror modifier reflects the leg across its origin, on X and on Y: four legs from one. Any change to "
              "the leg is made to all four.",
         steps=["Select the leg. Add Modifier > Generate > Mirror. Under Axis, click Y as well as X: four legs.",
                "Add a Bevel under the Mirror: Amount 0.004 m, Segments 2, Harden Normals; Shade Smooth. Material: "
                "Wood, from the list.",
                "Click the leg, Shift + click the table top, then press Ctrl + P > Object: the leg moves with the "
                "table.",
                "Try it: select the leg and press Tab, A, S, X, 1.3, Enter. All four legs change. Press Ctrl + Z, "
                "then Tab."],
         keys=[("Click", "select"), ("Shift + click", "add to the selection"), ("Ctrl + P", "parent to active"),
               ("Tab", "Edit Mode on and off"), ("A", "select all"), ("S", "scale"), ("X", "(while scaling) only X"),
               ("Enter", "confirm"), ("Ctrl + Z", "undo")],
         note="Mirror reflects across the object's origin (the orange dot), not the middle of the table. Move the leg "
              "in Object Mode and its origin goes too, so the copies land on the leg itself. To fix it, put the 3D "
              "cursor in the table's middle and use Object > Set Origin > Origin to 3D Cursor.",
         do=page(10)),
    dict(title="The furnished corner",
         goal="Sofa, rug and coffee table are in place. Look at them from all sides in Material Preview.",
         steps=["Press Z > Material Preview and orbit (middle mouse drag) round the room.",
                "In the Outliner, click the arrow beside Sofa: its parts are listed under it.",
                "Save: press Ctrl + S (File > Save)."],
         keys=[("Shift + A", "add menu"), ("Ctrl + A", "apply menu"), ("Ctrl + R", "loop cut"), ("E", "extrude"),
               ("Shift + D", "duplicate"), ("Ctrl + 2", "Subdivision Surface, level 2"), ("Ctrl + P", "parent"),
               ("Z", "shading menu"), ("Middle mouse drag", "orbit the view"), ("Ctrl + S", "save")],
         note="Try a three-seater: in Edit Mode, box select (B) the right half of the base and move it along X. Do "
              "the same with the right arm, and duplicate a cushion of each kind.",
         do=page(11)),
]
