"""Chopping boards: a round board and a rectangular one with a handle, both leaning against the back wall.

Teaches: a Circle filled with one face (an n-gon) and an inset ring to keep it flat; extruding for thickness; the
Bevel modifier; a hanging hole cut with a Boolean modifier and a hidden cutter; Subdivision Surface and why it
goes above the Boolean in the stack; half a plane with a Mirror modifier (axis Y, Clipping); extruding edges for a
handle and deleting a face for its hole; vertex bevels for rounded corners; Solidify filling the hole's walls;
rotating and placing a piece exactly with the sidebar.
"""
import math

import bmesh

from . import kit, layout

KEY = "kitchen_boards"
TITLE = "Chopping boards"
OBJECTS = ["Chopping Boards", "Chopping Board 2", "Chopping Board Cutter"]
COLL = "Kitchen"

# the round board (lying flat while it is modelled)
SIDES = 32
RADIUS = 0.15
RING = 0.012           # the inset ring that keeps the big face flat
THICK = 0.02
BEVEL = 0.004
HOLE_R = 0.011
HOLE_Y = RADIUS - 0.03  # the hole's centre, 3 cm in from the edge
# the board with a handle: half of it (y >= 0) is modelled, the Mirror makes the other half
HALF_L, HALF_W = 0.15, 0.11            # the board itself: 0.3 x 0.22 m
HANDLE_W, HANDLE_L = 0.03, 0.12        # half the handle's width, its length
CORNER, END_CORNER = 0.03, 0.012       # vertex bevels on the corners
THICK_2 = 0.018
BEVEL_2 = 0.003
# leaning against the back wall
WALL_Y = layout.KITCHEN_SIZE / 2
LEAN = 15                              # degrees from upright
SPOT = layout.KITCHEN["Chopping Boards"]
ROUND_X, RECT_X = SPOT[0] - 0.14, SPOT[0] + 0.13
FLAT_Y = 1.78                          # where they lie on the worktop while you model them
_s, _c = math.sin(math.radians(90 - LEAN)), math.cos(math.radians(90 - LEAN))
# location of each board's origin so its lowest point is on the worktop and its top 2 mm off the wall
ROUND_AT = (ROUND_X, WALL_Y - 0.002 - RADIUS * _c, layout.WORKTOP_HEIGHT + RADIUS * _s)
RECT_AT = (RECT_X, WALL_Y - 0.002 - (HALF_L + HANDLE_L) * _c, layout.WORKTOP_HEIGHT + HALF_L * _s)
ROUND_TURN = (math.radians(90 - LEAN), 0.0, 0.0)
RECT_TURN = (0.0, -math.radians(90 - LEAN), math.radians(90))


def _disc(stage):
    """The round board's mesh: 2 a circle filled with one face and an inset ring, 3 extruded for thickness."""
    bm = bmesh.new()
    ring = bmesh.ops.create_circle(bm, cap_ends=False, segments=SIDES, radius=RADIUS)["verts"]
    face = bm.faces.new(ring)                                                # F: one face, an n-gon
    face.normal_update()
    if face.normal.z < 0:
        face.normal_flip()
    bmesh.ops.inset_individual(bm, faces=[face], thickness=RING, use_even_offset=True)
    if stage >= 3:
        ext = bmesh.ops.extrude_face_region(bm, geom=bm.faces[:])
        bmesh.ops.translate(bm, verts=[v for v in ext["geom"] if isinstance(v, bmesh.types.BMVert)],
                            vec=(0, 0, THICK))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return bm


def _cutter(board):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=24, radius1=HOLE_R, radius2=HOLE_R, depth=THICK * 3)
    o = kit.mesh_object("Chopping Board Cutter", bm, kit.utilities(), location=(0, HOLE_Y, THICK / 2),
                        parent=board)
    o.display_type = "WIRE"
    o.hide_render = True
    return o


def _round(stage):
    """The round board at the end of page `stage` (2..5), or leaning on the wall (9)."""
    def build():
        o = kit.mesh_object("Chopping Boards", _disc(stage), kit.collection(COLL), smooth=stage >= 5,
                            location=(ROUND_X, FLAT_Y, layout.WORKTOP_HEIGHT))
        kit.paint(o, "Light Wood")
        if stage >= 3:
            kit.mod(o, "BEVEL", width=BEVEL, segments=3, limit_method="ANGLE")
        if stage >= 5:
            kit.mod(o, "SUBSURF", levels=2, render_levels=2)
        if stage >= 4:
            cutter = kit.put("Chopping Board Cutter", lambda: _cutter(o))
            kit.mod(o, "BOOLEAN", operation="DIFFERENCE", solver="EXACT", object=cutter)
        if stage >= 9:
            o.location, o.rotation_euler = ROUND_AT, ROUND_TURN
        return o
    return kit.put("Chopping Boards", build)


def _paddle(stage):
    """Half the second board, y >= 0 (the Mirror makes the rest): 6 a half plane, 7 with the handle, its hole
    and rounded corners."""
    bm = bmesh.new()
    if stage < 7:
        vs = [bm.verts.new(p) for p in ((-HALF_L, 0, 0), (HALF_L, 0, 0), (HALF_L, HALF_W, 0), (-HALF_L, HALF_W, 0))]
        bm.faces.new(vs)
        return bm
    # columns along x, rows across y: the loop cuts at y = 0.015 and 0.03, the handle's two cuts
    xs_body, xs_handle = (-HALF_L, HALF_L), [HALF_L + HANDLE_L * i / 3 for i in range(4)]
    ys_body, ys_handle = (0.0, HANDLE_W / 2, HANDLE_W, HALF_W), (0.0, HANDLE_W / 2, HANDLE_W)
    grid = {}

    def vert(x, y):
        key = (round(x, 6), round(y, 6))
        if key not in grid:
            grid[key] = bm.verts.new((x, y, 0))
        return grid[key]

    def quads(xs, ys, skip=()):
        for i in range(len(xs) - 1):
            for j in range(len(ys) - 1):
                if (i, j) in skip:
                    continue
                bm.faces.new((vert(xs[i], ys[j]), vert(xs[i + 1], ys[j]), vert(xs[i + 1], ys[j + 1]),
                              vert(xs[i], ys[j + 1])))
    quads(xs_body, ys_body)
    quads(xs_handle, ys_handle, skip={(1, 0)})              # the hole: the middle face next to the mirror line
    bm.normal_update()
    # round the corners: the board's two outer ones, the handle's end
    corners = [grid[(round(-HALF_L, 6), HALF_W)], grid[(HALF_L, HALF_W)]]
    bmesh.ops.bevel(bm, geom=corners, offset=CORNER, segments=4, affect="VERTICES", profile=0.5)
    end = grid[(round(xs_handle[-1], 6), HANDLE_W)]
    bmesh.ops.bevel(bm, geom=[end], offset=END_CORNER, segments=3, affect="VERTICES", profile=0.5)
    for f in bm.faces:
        if f.normal.z < 0:
            f.normal_flip()
    return bm


def _rect(stage):
    """The board with a handle at the end of page `stage` (6..8), or leaning on the wall (9)."""
    def build():
        o = kit.mesh_object("Chopping Board 2", _paddle(stage), kit.collection(COLL), smooth=stage >= 8,
                            location=(RECT_X + 0.04, FLAT_Y, layout.WORKTOP_HEIGHT))
        kit.paint(o, "Wood")
        kit.mod(o, "MIRROR", use_axis=(False, True, False), use_clip=True, use_mirror_merge=True)
        if stage >= 8:
            kit.mod(o, "SOLIDIFY", thickness=THICK_2, offset=1.0, use_even_offset=True, use_rim=True)
            kit.mod(o, "BEVEL", width=BEVEL_2, segments=2, limit_method="ANGLE")
            kit.mod(o, "SUBSURF", levels=2, render_levels=2)
        if stage >= 9:
            o.location, o.rotation_euler = RECT_AT, RECT_TURN
        return o
    return kit.put("Chopping Board 2", build)


def _settle(*objs):
    """Nudge leaning boards so they really touch: the lowest point on the worktop, the top just off the wall."""
    import bpy
    for o in objs:
        bpy.context.view_layer.update()
        lo, hi = kit.bounds([o])
        o.location.z += layout.WORKTOP_HEIGHT - lo.z
        o.location.y += (WALL_Y - 0.002) - hi.y


def page(stage):
    def do():
        if stage <= 5:
            kit.show(_round(stage))
            return
        if stage <= 8:
            kit.need("Chopping Boards", lambda: _round(5))
            kit.show(_rect(stage))
            return
        a, b = _round(9), _rect(9)
        _settle(a, b)
        kit.show(a, b)
    return do


def final():
    a = kit.need("Chopping Boards", lambda: _settled(_round))
    b = kit.need("Chopping Board 2", lambda: _settled(_rect))
    return [a, b, kit.need("Chopping Board Cutter", lambda: _cutter(a))]


def _settled(make):
    o = make(9)
    _settle(o)
    return o


def check():
    import bpy
    a, b = bpy.data.objects["Chopping Boards"], bpy.data.objects["Chopping Board 2"]
    cutter = bpy.data.objects["Chopping Board Cutter"]
    stack = lambda o: [m.type for m in o.modifiers]                       # noqa: E731
    assert stack(a) == ["BEVEL", "SUBSURF", "BOOLEAN"], stack(a)          # Subdivision before the hole is cut
    assert a.modifiers["Boolean"].object == cutter and cutter.parent == a and cutter.hide_render
    assert stack(b) == ["MIRROR", "SOLIDIFY", "BEVEL", "SUBSURF"], stack(b)
    assert tuple(b.modifiers["Mirror"].use_axis) == (False, True, False) and b.modifiers["Mirror"].use_clip
    # the round board's base mesh: all its faces in two flat layers, the n-gons ringed by an inset
    assert {round(v.co.z, 4) for v in a.data.vertices} == {0.0, THICK}
    # the hole goes through: the board with the Boolean has more faces than without it
    dg = bpy.context.evaluated_depsgraph_get()
    with_hole = len(a.evaluated_get(dg).data.polygons)
    a.modifiers["Boolean"].show_viewport = False
    without = len(a.evaluated_get(bpy.context.evaluated_depsgraph_get()).data.polygons)
    a.modifiers["Boolean"].show_viewport = True
    assert with_hole > without, (with_hole, without)
    # the handle's hole: a face missing from the half plane, so Solidify gives it walls
    me = b.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
    bm = bmesh.new()
    bm.from_mesh(me)
    assert all(e.is_manifold for e in bm.edges), "the handle board has holes in its surface"
    bm.free()
    b.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh_clear()
    # real-world size and placing: standing on the worktop, leaning back against the wall, side by side
    for o, length in ((a, 2 * RADIUS), (b, 2 * HALF_L + HANDLE_L)):
        lo, hi = kit.bounds([o])
        assert abs(lo.z - layout.WORKTOP_HEIGHT) < 1e-3, (o.name, lo.z)
        assert WALL_Y - 0.004 < hi.y < WALL_Y, (o.name, hi.y)
        tall = hi.z - lo.z
        assert abs(tall - length * math.cos(math.radians(LEAN))) < 0.012, (o.name, tall)
    alo, ahi = kit.bounds([a])
    blo, bhi = kit.bounds([b])
    assert ahi.x < blo.x, "the boards overlap"
    assert abs((bhi.x - blo.x) - 2 * HALF_W) < 0.004, bhi.x - blo.x


PAGES = [
    dict(title="What you will make",
         goal="Two wooden chopping boards leaning against the back wall: a round one with a hole to hang it by, and "
              "a long one with a handle. The long one is modelled as one half with a Mirror, so it is symmetrical.",
         steps=["Press Ctrl + N > General (File > New > General) for a new file, or keep your kitchen. The boards "
                "end up on the worktop against the back wall, near X 0.95.",
                "Click the default cube, if there is one, press X (delete) and click Delete.",
                "While you model them, the boards lie flat on the worktop. Numpad 7 (top view) looks down on them; "
                "the last page stands them up.",
                "Look around: middle mouse drag to orbit, Shift + middle mouse drag to pan, mouse wheel to zoom. "
                "Numpad . zooms in on what is selected."],
         keys=[("Ctrl + N", "new file"), ("Click", "select"), ("X", "delete"), ("Numpad 7", "top view"),
               ("Middle mouse drag", "orbit the view"), ("Shift + middle mouse drag", "pan the view"),
               ("Mouse wheel", "zoom"), ("Numpad .", "zoom to the selection"), ("Ctrl + Z", "undo")],
         note="On every page, Do It for Me jumps to the end of that page, so you can start anywhere. An object of "
              "yours with the same name is kept (renamed and hidden). Ctrl + Z undoes a Do It for Me."),
    dict(title="A round board: a circle, filled",
         goal="The round board starts as a circle of 32 points, 30 cm across, filled with one face. An inset ring "
              "round that face keeps it flat when it is smoothed later.",
         steps=["Press Shift + A (add menu) > Mesh > Circle. In the Adjust Last Operation panel (bottom left), set "
                "Vertices 32, Radius 0.15 m, Fill Type Nothing.",
                f"Press N (the sidebar). In its Item tab, set Location X {ROUND_X:.2f}, Y {FLAT_Y}, Z 0.9.",
                "Press F2 (rename), type Chopping Boards (the first of the pair) and press Enter.",
                "Press Tab (Edit Mode on and off). All the points are selected: press F (fill). One face fills the "
                "circle.",
                "Press I (inset), type 0.012 and press Enter: a ring 12 mm wide round a smaller middle face. Press "
                "Tab.",
                "In the Properties editor, open the Material tab (the red sphere, at the bottom of the tabs). Click "
                "New, name it Light Wood and make it a pale honey brown."],
         keys=[("Shift + A", "add menu"), ("N", "sidebar on and off"), ("F2", "rename"), ("Enter", "confirm"),
               ("Tab", "Edit Mode on and off"), ("F", "fill: make a face"), ("I", "inset")],
         note="A face with more than four corners (an n-gon) is fine while flat, but Subdivision pulls it in and "
              "dents the rim. The inset ring keeps that away from the rim.",
         do=page(2)),
    dict(title="Thickness: extrude, then a Bevel",
         goal="Pull the flat circle up into a board 2 cm thick, then round its sharp edges with a Bevel modifier.",
         steps=["Click the board, press Tab and A (select all). Press E (extrude), Z, type 0.02 and press Enter: a "
                "solid board, with sides.",
                "Press Tab to go back to Object Mode.",
                "In the Modifier tab (the blue wrench), click Add Modifier > Generate > Bevel. Set Amount 0.004 m "
                "and Segments 3.",
                "Limit Method stays Angle, so only the rims are rounded."],
         keys=[("Click", "select"), ("Tab", "Edit Mode on and off"), ("A", "select all"), ("E", "extrude"),
               ("Z", "(while moving) only up and down"), ("Enter", "confirm")],
         note="Extruding a lone flat face keeps the original too, so you get a closed solid: a top, a bottom and "
              "sides. The Boolean on the next page (a cut with another object) needs that.",
         do=page(3)),
    dict(title="A hole for hanging: Boolean",
         goal="Cut a round hole near the edge with a Boolean modifier: a hidden cylinder is the cutter, and the "
              "board shows the hole where they overlap.",
         steps=[f"Press Shift + A > Mesh > Cylinder. In the Adjust Last Operation panel, set Vertices 24, Radius "
                f"{HOLE_R} m, Depth 0.06 m.",
                f"In the same panel, set Location X {ROUND_X:.2f}, Y {FLAT_Y + HOLE_Y:.2f}, Z 0.91. Press F2: "
                "Chopping Board Cutter.",
                "Click the board. Add Modifier > Generate > Boolean: Difference, Solver Exact. Click the Object field "
                "and pick Chopping Board Cutter.",
                "Click the cutter. In Object Properties (the orange square) > Viewport Display, set Display As: "
                "Wire. In the Outliner, click its camera icon so it never renders.",
                "Parent the cutter to the board: click the cutter, Shift + click the board, press Ctrl + P > Object.",
                "Click the cutter and press G (move): the hole follows it. Right-click to cancel."],
         keys=[("Shift + A", "add menu"), ("F2", "rename"), ("Click", "select"),
               ("Shift + click", "add to the selection"), ("Ctrl + P", "parent to the active object"), ("G", "move"),
               ("Right-click", "cancel a move")],
         note="Stray faces, or no hole? Both meshes must be closed, with no gaps in their surface.",
         do=page(4)),
    dict(title="Smooth it: Subdivision, and the stack's order",
         goal="Subdivision Surface smooths the 32-sided outline into a true circle and softens the bevel. Where it "
              "sits in the modifier stack matters.",
         steps=["Click the board and press Ctrl + 2 (in Object Mode: adds a Subdivision Surface). Then pick Object > "
                "Shade Smooth.",
                "The new modifier goes at the bottom, after the Boolean. Look closely at the hole's edge: it is "
                "smoothed into ripples.",
                "In the Boolean's header, click the small down arrow and pick Move to Last.",
                "The order is now Bevel, Subdivision, Boolean: a smooth board, then a clean hole."],
         keys=[("Click", "select"), ("Ctrl + 2", "add Subdivision Surface, level 2")],
         note="Modifiers run from the top down, so cut the hole last, into the finished smooth surface.",
         do=page(5)),
    dict(title="A board with a handle: half a plane and a Mirror",
         goal="The second board is symmetrical from side to side. Model one half and let a Mirror modifier make the "
              "other, so both sides always match.",
         steps=["Press Shift + A > Mesh > Plane. In the sidebar (N), set Location X 1.12, Y 1.78, Z 0.9. Press F2: "
                "Chopping Board 2.",
                "Press Tab and A. Press S (scale), X, 0.15, Enter, then S, Y, 0.11, Enter: 30 cm long, 22 cm wide.",
                "Hover over one of the short edges and press Ctrl + R (loop cut): the yellow line runs the board's "
                "length. Click, then right-click to keep it in the middle.",
                "Press Numpad 7 (top view) and 1 (vertex select). Drag a box round the two corner points along the "
                "bottom edge (the -Y side), then press X > Vertices.",
                "Add Modifier > Generate > Mirror. Axis: untick X, tick Y. Tick Clipping, so the points on the "
                "middle line stay on it.",
                "In the Material tab, click New, name it Wood and make it a mid brown."],
         keys=[("Shift + A", "add menu"), ("N", "sidebar on and off"), ("F2", "rename"),
               ("Tab", "Edit Mode on and off"), ("A", "select all"), ("S", "scale"),
               ("X", "(while scaling) along X; delete menu"), ("Y", "(while scaling) along Y"), ("Enter", "confirm"),
               ("Ctrl + R", "loop cut"), ("Click", "confirm"), ("Right-click", "(loop cut) keep it centred"),
               ("Numpad 7", "top view"), ("1", "vertex select"), ("Drag", "box select")],
         note="The Mirror reflects across the object's origin, so the origin must sit on the middle line. If a "
              "mirrored half jumps to the wrong place, the origin has moved: Object > Set Origin puts it back.",
         do=page(6)),
    dict(title="The handle and its hole",
         goal="Extrude a 12 cm handle from the end and cut it into even faces. Delete one next to the middle line: "
              "mirrored, it is a hole to hang the board by.",
         steps=["Press Tab. Press Ctrl + R on the short end edge, click and right-click: a new line along the board.",
                "With it selected, look at the sidebar's Item tab: under Median, click Local, then set Y to 0.03.",
                "Press 1. Click one of the two points at the right-hand end between that line and the middle, and "
                "Shift + click the other. Press E, X, 0.12, Enter: half the handle, 6 cm wide once mirrored.",
                "Press Ctrl + R across the handle, scroll the mouse wheel to 2 cuts, click, right-click. Then "
                "Ctrl + R on the handle's end edge for a line along its middle.",
                "Press 3 (face select), click the face in the middle of the handle that touches the mirror line, and "
                "press X > Faces.",
                "Round the corners: press 1, select the board's two outer corner points and press Ctrl + Shift + B "
                "(bevel vertices), 0.03. Scroll to 4 segments and click. Do the handle's end corner the same with "
                "0.012 and 3 segments."],
         keys=[("Tab", "Edit Mode on and off"), ("Ctrl + R", "loop cut"), ("Click", "select / confirm"),
               ("Right-click", "(loop cut) keep it centred"), ("1", "vertex select"),
               ("Shift + click", "add to the selection"), ("E", "extrude"), ("X", "(while moving) along X"),
               ("Enter", "confirm"), ("Mouse wheel", "(loop cut, bevel) more or fewer"), ("3", "face select"),
               ("Ctrl + Shift + B", "bevel vertices")],
         note="Points on the mirror line must stay on it, or a slit opens down the middle. Clipping holds them there "
              "while you move them.",
         do=page(7)),
    dict(title="Thickness, Bevel and Subdivision",
         goal="Give the second board its thickness with Solidify, which also lines the handle's hole, then round "
              "every edge with Bevel and Subdivision.",
         steps=["Press Tab for Object Mode. Add Modifier > Generate > Solidify: Thickness 0.018 m, Offset 1 (the "
                "board grows up from the worktop), tick Even Thickness.",
                "Fill Rim stays on: it makes the edges and the hole's walls.",
                "Add Modifier > Generate > Bevel: Amount 0.003 m, Segments 2.",
                "Press Ctrl + 2 for Subdivision, then Object > Shade Smooth. The square hole turns into a rounded "
                "slot.",
                "The stack reads Mirror, Solidify, Bevel, Subdivision: a whole board first, then its thickness, then "
                "its edges, then smoothing."],
         keys=[("Tab", "Edit Mode on and off"), ("Ctrl + 2", "add Subdivision Surface, level 2")],
         note="The farther the nearest loops are from the hole, the rounder Subdivision makes it. For a squarer "
              "hole, add loop cuts close round it.",
         do=page(8)),
    dict(title="Lean them against the wall",
         goal=f"Stand both boards up on the worktop, leaning back {LEAN} degrees so their tops rest against the "
              "wall, the round one beside the long one.",
         steps=[f"Click the round board. In the sidebar's Item tab, set Rotation X {90 - LEAN}, Y 0, Z 0 and "
                f"Location X {ROUND_X:.2f}, Y 1.959, Z 1.044.",
                f"Click the long board. Set Rotation X 0, Y -{90 - LEAN}, Z 90 (handle up, facing the room) and "
                f"Location X {RECT_X:.2f}, Y 1.928, Z 1.045.",
                "Press Numpad 3 (side view): each board's lowest edge should sit on the worktop and its top just "
                "touch the wall.",
                "If not, nudge it: press G, then Z or Y, and move the mouse. Click to confirm.",
                "To try next: copy the long board (Shift + D) for a thinner third one in Dark Wood, with its handle "
                "extruded longer."],
         keys=[("Shift + A", "add menu"), ("Tab", "Edit Mode on and off"), ("E", "extrude"),
               ("Ctrl + R", "loop cut"), ("Ctrl + Shift + B", "bevel vertices"),
               ("Ctrl + 2", "add Subdivision Surface, level 2"), ("Numpad 3", "side view"), ("G", "move"),
               ("Z", "(while moving) only up and down"), ("Shift + D", "duplicate")],
         note="Typing rotations in the sidebar is exact; R, X, 75 by hand does the same. Rotation needs no "
              "applying: only scale does, for modifiers to measure right.",
         do=page(9)),
]
