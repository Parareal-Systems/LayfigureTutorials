"""A roll-top bread box: a cube cut down to half and mirrored, opened, its sides rounded, its back and base split
into planks, a roll of slats spun along an arc, and a knob.

Teaches: setting a mesh's origin by moving it in Edit Mode; the Mirror modifier (Clipping); deleting faces; a vertex
bevel for a large rounded corner; loop cuts to mark planks and Split > Faces by Edges to part them; Solidify and
Bevel to make boards with grooves; Spin round the 3D cursor; extruding edges; rounded slats (a three-segment
bevel); a squashed UV sphere; parenting.
"""
import math

import bmesh
import bpy
from mathutils import Vector

from . import kit, layout

KEY = "kitchen_breadbox"
TITLE = "A bread box"
OBJECTS = ["Bread Box", "Bread Box Roll", "Bread Box Knob"]

W, D, H = 0.21, 0.14, 0.24          # half the width, half the depth, the height: 42 x 28 x 24 cm
CORNER = 0.15                       # the sides' rounded front corner
BOARD = 0.012                       # the boards' thickness (Solidify)
PLANKS = 3                          # the back and the base, each cut into three planks
ARC_Y, ARC_Z = -D + CORNER, H - CORNER     # the corner's (and the roll's) centre: Y 0.01, Z 0.09
ROLL_R = CORNER - 0.005             # the slats run 5 mm inside the sides' curve
ROLL_X = W - BOARD - 0.001          # ... and between the sides
SLAT = 0.008                        # the slats' thickness
ARC_STEPS = 8
FRONT_STEPS, FRONT_STEP = 2, (ARC_Z - BOARD) / 2      # the roll comes down to the base in two slats ...
TOP_STEPS, TOP_STEP = 3, 0.039                         # ... and runs back along the top in three
KNOB_R, KNOB_SQUASH = 0.014, 0.6
KNOB_Y, KNOB_Z = ARC_Y - ROLL_R - 0.004, 0.07


# -- the body -------------------------------------------------------------------------------------------------------
def _face(bm, vs, outward):
    f = bm.faces.new(vs)
    f.normal_update()
    if f.normal.dot(Vector(outward)) < 0:
        f.normal_flip()
    return f


def _body_mesh(stage):
    """The right half of the box at the end of page `stage`: 2 a closed box, 3 opened with its side's corner
    rounded, 4 its back and base cut into planks and split apart."""
    bm = bmesh.new()
    cuts = stage >= 4
    zs = [H * k / PLANKS for k in range(PLANKS + 1)] if cuts else [0.0, H]          # the back's planks
    ys = [-D + 2 * D * k / PLANKS for k in range(PLANKS + 1)] if cuts else [-D, D]  # the base's planks
    made = {}

    def v(x, y, z):
        key = (round(x, 6), round(y, 6), round(z, 6))
        if key not in made:
            made[key] = bm.verts.new((x, y, z))
        return made[key]
    base = [_face(bm, [v(0, a, 0), v(W, a, 0), v(W, b, 0), v(0, b, 0)], (0, 0, -1)) for a, b in zip(ys, ys[1:])]
    back = [_face(bm, [v(0, D, a), v(W, D, a), v(W, D, b), v(0, D, b)], (0, 1, 0)) for a, b in zip(zs, zs[1:])]
    _face(bm, [v(W, y, 0) for y in ys] + [v(W, D, z) for z in zs[1:]] + [v(W, -D, H)], (1, 0, 0))     # the side
    top = _face(bm, [v(0, -D, H), v(W, -D, H), v(W, D, H), v(0, D, H)], (0, 0, 1))
    front = _face(bm, [v(0, -D, 0), v(W, -D, 0), v(W, -D, H), v(0, -D, H)], (0, -1, 0))
    if stage < 3:
        return bm
    bmesh.ops.delete(bm, geom=[top, front], context="FACES")
    bmesh.ops.bevel(bm, geom=[v(W, -D, H)], offset=CORNER, segments=ARC_STEPS, profile=0.5, affect="VERTICES",
                    clamp_overlap=True)
    if cuts:                                    # Split > Faces by Edges on the planks' seams
        seams = [e for e in bm.edges if len(e.link_faces) == 2 and
                 (all(f in base for f in e.link_faces) or all(f in back for f in e.link_faces))]
        bmesh.ops.split_edges(bm, edges=seams)
    return bm


def _body_builder(stage):
    def build():
        o = kit.mesh_object("Bread Box", _body_mesh(stage), kit.collection("Kitchen"))
        layout.place(o, layout.KITCHEN, "Bread Box")
        kit.mod(o, "MIRROR", use_axis=(True, False, False), use_clip=True, use_mirror_merge=True)
        if stage >= 5:
            kit.mod(o, "SOLIDIFY", thickness=BOARD, offset=-1.0, use_even_offset=True)
            kit.mod(o, "BEVEL", width=0.002, segments=2, limit_method="ANGLE", harden_normals=True)
            kit.shade(o, True)
        if stage >= 9:
            kit.paint(o, "Light Wood")
        return o
    return build


# -- the roll top ----------------------------------------------------------------------------------------------------
def _roll_mesh(stage):
    """Half the roll: one edge spun a quarter turn round the corner's centre, then run down to the base and back
    along the top; from page 7 split into separate slats."""
    bm = bmesh.new()
    y0 = ARC_Y - ROLL_R
    a, b = bm.verts.new((0, y0, ARC_Z)), bm.verts.new((ROLL_X, y0, ARC_Z))
    first = bm.edges.new((a, b))
    r = bmesh.ops.spin(bm, geom=[a, b, first], cent=(0, ARC_Y, ARC_Z), axis=(1, 0, 0), angle=-math.pi / 2,
                       steps=ARC_STEPS)
    last = [e for e in r["geom_last"] if isinstance(e, bmesh.types.BMEdge)][0]

    def extrude(edge, step, times):
        for _i in range(times):
            g = bmesh.ops.extrude_edge_only(bm, edges=[edge])["geom"]
            bmesh.ops.translate(bm, vec=step, verts=[x for x in g if isinstance(x, bmesh.types.BMVert)])
            edge = [x for x in g if isinstance(x, bmesh.types.BMEdge) and all(p in g for p in x.verts)][0]
    extrude(last, (0, TOP_STEP, 0), TOP_STEPS)
    extrude(first, (0, 0, -FRONT_STEP), FRONT_STEPS)
    centre = Vector((0, ARC_Y, ARC_Z))
    if sum(f.normal.dot(f.calc_center_median() - centre) for f in bm.faces) < 0:    # the faces point outwards
        for f in bm.faces:
            f.normal_flip()
    if stage >= 7:                              # Split > Faces by Edges on everything: every slat on its own
        bmesh.ops.split_edges(bm, edges=[e for e in bm.edges if len(e.link_faces) == 2])
    return bm


def _roll_builder(box, stage):
    def build():
        o = kit.mesh_object("Bread Box Roll", _roll_mesh(stage), kit.collection("Kitchen"), parent=box)
        kit.mod(o, "MIRROR", use_axis=(True, False, False), use_clip=True, use_mirror_merge=True)
        if stage >= 7:
            kit.mod(o, "SOLIDIFY", thickness=SLAT, offset=-1.0, use_even_offset=True)
            kit.mod(o, "BEVEL", width=0.0025, segments=3, limit_method="ANGLE", harden_normals=True)
            kit.shade(o, True)
        if stage >= 9:
            kit.paint(o, "Light Wood")
        return o
    return build


def _knob_builder(box, stage):
    def build():
        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=8, radius=KNOB_R)
        bmesh.ops.scale(bm, vec=(1, KNOB_SQUASH, 1), verts=bm.verts)
        o = kit.mesh_object("Bread Box Knob", bm, kit.collection("Kitchen"), location=(0, KNOB_Y, KNOB_Z),
                            parent=box, smooth=True)
        if stage >= 9:
            kit.paint(o, "Dark Wood")
        return o
    return build


def page(stage):
    def do():
        if stage <= 5 or stage == 9:
            box = kit.put("Bread Box", _body_builder(stage))
        else:
            box = kit.need("Bread Box", _body_builder(5))
        shown = box
        if stage in (6, 7, 9):
            shown = kit.put("Bread Box Roll", _roll_builder(box, stage))
        elif stage == 8:
            kit.need("Bread Box Roll", _roll_builder(box, 7))
        if stage >= 8:
            knob = kit.put("Bread Box Knob", _knob_builder(box, stage))
            shown = knob if stage == 8 else box
        if stage == 9:
            kit.show(box, *[c for c in box.children if kit.mine(c)])
        else:
            kit.show(shown, mode="EDIT" if stage in (2, 3, 4) else None)
    return do


def final():
    box = kit.need("Bread Box", _body_builder(9))
    return [box, kit.need("Bread Box Roll", _roll_builder(box, 9)), kit.need("Bread Box Knob", _knob_builder(box, 9))]


def _parts(o):
    """How many separate pieces (linked by edges) the object's own mesh has."""
    me = o.data
    parent = list(range(len(me.vertices)))

    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    for e in me.edges:
        a, b = root(e.vertices[0]), root(e.vertices[1])
        parent[a] = b
    return len({root(i) for i in range(len(me.vertices))})


def check():
    box, roll, knob = (bpy.data.objects[n] for n in OBJECTS)
    assert [m.type for m in box.modifiers] == ["MIRROR", "SOLIDIFY", "BEVEL"], [m.type for m in box.modifiers]
    assert [m.type for m in roll.modifiers] == ["MIRROR", "SOLIDIFY", "BEVEL"], [m.type for m in roll.modifiers]
    assert box.modifiers["Mirror"].use_clip and roll.modifiers["Mirror"].use_clip
    assert roll.parent == box and knob.parent == box
    n = FRONT_STEPS + ARC_STEPS + TOP_STEPS
    assert len(roll.data.polygons) == n and _parts(roll) == n, ("every slat on its own", _parts(roll))
    assert len(box.data.polygons) == 2 * PLANKS + 1, len(box.data.polygons)    # base and back planks, one side
    lo, hi = kit.bounds([box, roll, knob])
    size = hi - lo
    x, y, z, _t = layout.KITCHEN["Bread Box"]
    assert abs(size.x - 2 * W) < 0.003 and 2 * D - 0.003 < size.y < 2 * D + 0.012 and abs(size.z - H) < 0.003, size
    assert abs(lo.z - layout.WORKTOP_HEIGHT) < 1e-3, ("it stands on the worktop", lo.z)
    blo, bhi = kit.bounds([box])
    rlo, rhi = kit.bounds([roll])
    assert rlo.x > blo.x + 0.005 and rhi.x < bhi.x - 0.005, "the roll runs between the sides"
    assert rhi.z <= bhi.z and rlo.z < blo.z + BOARD + 0.002, "the roll reaches down to the base, under the sides' top"
    klo, khi = kit.bounds([knob])
    assert khi.y > rlo.y and klo.y < rlo.y, "the knob sits on the front of the roll"
    assert (khi.y - klo.y) < 0.7 * (khi.x - klo.x), "the knob is squashed"
    assert [s.material.name for s in box.material_slots] == ["Light Wood"]
    assert [s.material.name for s in knob.material_slots] == ["Dark Wood"]


_X, _Y, _Z, _T = layout.KITCHEN["Bread Box"]

PAGES = [
    dict(title="What you will make",
         goal="A wooden roll-top bread box for the worktop, 42 cm wide, 28 cm deep and 24 cm tall. The box comes "
              "from one cube, its rolling front is a row of slats spun along a curve, and a knob finishes it.",
         steps=["Press Ctrl + N > General (File > New > General) for a new file, or keep your kitchen. The bread box "
                f"stands on the worktop at X {_X}, Y {_Y}, {_Z * 100:.0f} cm up.",
                "Click the default cube, if there is one, press X (delete) and click Delete: you will add your own.",
                "Look around: middle mouse drag to orbit, Shift + middle mouse drag to pan, mouse wheel to zoom. "
                "Numpad . zooms in on what is selected.",
                "Numpad 1, Numpad 3 and Numpad 7 look from the front, the side and the top."],
         keys=[("Ctrl + N", "new file"), ("Click", "select"), ("X", "delete"), ("Middle mouse drag", "orbit the view"),
               ("Shift + middle mouse drag", "pan the view"), ("Mouse wheel", "zoom"),
               ("Numpad .", "zoom to the selection"), ("Numpad 1", "front view"), ("Numpad 3", "side view"),
               ("Numpad 7", "top view"), ("Ctrl + Z", "undo")],
         note="On every page, Do It for Me jumps to the end of that page, so you can start anywhere. An object of "
              "yours with the same name is kept (renamed and hidden). Ctrl + Z undoes a Do It for Me."),
    dict(title="A box from a cube, and a Mirror",
         goal="Start with a cube the size of the box, standing on its spot, and keep only its right half: a Mirror "
              "modifier shows the left.",
         steps=[f"Press Shift + A (add menu) > Mesh > Cube. In the sidebar (N), Item tab, set Location X {_X}, "
                f"Y {_Y}, Z {_Z}. Press F2 (rename), type Bread Box, Enter.",
                "Press Tab (Edit Mode on and off). Scale the 2 m cube with S (scale) and an axis: "
                f"S, X, {W}, Enter; S, Y, {D}, Enter; S, Z, {H / 2}, Enter.",
                f"Press G (move), Z, {H / 2}, Enter: the box stands on the worktop. Its origin, the point the "
                "Mirror mirrors across, stays under its middle.",
                "Hover over the front's top edge and press Ctrl + R (loop cut), so the yellow line runs down the "
                "middle. Click, then right-click.",
                "Press 1 (vertex select), Alt + Z (X-ray: select through) and Numpad 1 (front view). Press B (box "
                "select), drag round every point left of the middle line and press X (delete) > Vertices.",
                "In the Modifier tab (the blue wrench), click Add Modifier > Generate > Mirror: Axis X, tick "
                "Clipping."],
         keys=[("Shift + A", "add menu"), ("N", "sidebar on and off"), ("F2", "rename"), ("Enter", "confirm"),
               ("Tab", "Edit Mode on and off"), ("S", "scale"), ("X", "(while scaling) along X; delete menu"),
               ("Y", "(while scaling) along Y"), ("Z", "(while scaling or moving) along Z"), ("G", "move"),
               ("Ctrl + R", "loop cut"), ("Click", "confirm"), ("Right-click", "(loop cut) keep it centred"),
               ("1", "vertex select"), ("Alt + Z", "X-ray on and off"), ("Numpad 1", "front view"),
               ("B", "box select"), ("Drag", "draw the box")],
         note="Scaling in Edit Mode changes the mesh, not the object, so the object's scale stays 1. Solidify and "
              "Bevel need that to come out the right size.",
         mode="EDIT",
         do=page(2)),
    dict(title="Open the front, round the sides",
         goal="A roll-top box has no top and no front: the roll closes them. Delete those faces, then round the "
              "side's front top corner into a big curve for the roll to follow.",
         steps=["Press 3 (face select). Click the top face, Shift + click the front face, then press X > Faces.",
                "Press 1 (vertex select) and Numpad 3 (side view). Click the side's top front corner (top left in "
                "this view).",
                f"Press Ctrl + Shift + B (bevel vertices), type {CORNER} and press Enter. In the Bevel panel (bottom "
                f"left), set Segments to {ARC_STEPS}.",
                f"The side now curves from {(H - CORNER) * 100:.0f} cm up at the front over to the top. The Mirror "
                "rounds the left side too."],
         keys=[("3", "face select"), ("Click", "select"), ("Shift + click", "add to the selection"),
               ("X", "delete menu"), ("1", "vertex select"), ("Numpad 3", "side view"),
               ("Ctrl + Shift + B", "bevel vertices"), ("Enter", "confirm")],
         note="A vertex bevel this big needs a corner with nothing else on it. With the top and the front gone, "
              "the corner belongs to the side alone.",
         mode="EDIT",
         do=page(3)),
    dict(title="Planks",
         goal="Boxes are made of boards. Cut the back and the base into three planks each, and split them apart "
              "along the cuts.",
         steps=["Press Ctrl + Numpad 1 (back view). Hover over the back's middle (left) edge and press Ctrl + R, so "
                "the yellow line runs across the back. Click, then right-click.",
                "In the Loop Cut and Slide panel (bottom left), set Number of Cuts to 2.",
                "With the two new loops still selected, press Alt + M (split menu) > Faces by Edges. The back is now "
                "three planks.",
                "Press Ctrl + Numpad 7 (bottom view). Press Ctrl + R over one of the base's front-to-back edges, so "
                "the lines run from side to side. Click, right-click, and set Number of Cuts 2.",
                "Press Alt + M > Faces by Edges again.",
                "Nothing seems to have changed: the splits show once the planks have thickness."],
         keys=[("Ctrl + Numpad 1", "back view"), ("Ctrl + R", "loop cut"), ("Click", "confirm"),
               ("Right-click", "(loop cut) keep it centred"), ("Alt + M", "split menu"),
               ("Ctrl + Numpad 7", "bottom view")],
         note="Faces by Edges cuts along the selected edges like scissors through card, but keeps the planks in "
              "one object. So one set of modifiers does them all.",
         mode="EDIT",
         do=page(4)),
    dict(title="Boards: Solidify and Bevel",
         goal="Solidify gives every face a thickness of 1.2 cm, and Bevel rounds every board's edges. The planks "
              "have their own edges now, so a fine groove shows between them.",
         steps=["Press Tab for Object Mode. Add Modifier > Generate > Solidify: Thickness 0.012 m, Offset -1, tick "
                "Even Thickness. Offset -1 grows the boards inwards, so the outside stays 42 x 28 cm.",
                "Add Modifier > Generate > Bevel: Amount 0.002 m, Segments 2, Limit Method Angle; under Shading, "
                "tick Harden Normals.",
                "Right-click > Shade Smooth: the bevels shade round, and Harden Normals keeps the boards flat.",
                "Middle mouse drag to orbit round to the back and underneath: three planks each, with grooves "
                "between them."],
         keys=[("Tab", "Edit Mode on and off"), ("Right-click", "object menu"), ("Middle mouse drag", "orbit the view"),
               ("A", "select all"), ("Shift + N", "(Edit Mode) faces point outwards")],
         note="Boards growing outwards? Their faces point the wrong way: press Tab, A, then Shift + N (Mesh > "
              "Normals > Recalculate Outside), and Tab again.",
         do=page(5)),
    dict(title="The roll top: Spin",
         goal="The rolling front follows the sides' curve. Make it from a single edge spun a quarter turn round the "
              "curve's centre, then carry it on down to the base and back along the top.",
         steps=["Put the 3D cursor at the curve's centre: sidebar (N) > View tab > 3D Cursor "
                f"X {_X}, Y {_Y + ARC_Y:.2f}, Z {_Z + ARC_Z:.2f}.",
                "Press Shift + A > Mesh > Plane, then F2: Bread Box Roll. Press Tab, A, then M (merge) > At Center.",
                f"Press G, Y, {-ROLL_R}, Enter: the point is on the front, 5 mm inside the curve. Then E (extrude), X, "
                f"{ROLL_X:.3f}, Enter: an edge across to the right side.",
                f"Press Numpad 3 and Alt + E (extrude menu) > Spin. In the Spin panel (bottom left), set Steps "
                f"{ARC_STEPS} and Angle 90 (-90 if it curls downwards): the edge sweeps up the curve to the top.",
                f"Press 2 (edge select). Click the last edge, at the top, and press E, Y, {TOP_STEP}, Enter three "
                f"times. Click the first edge, at the front, and E, Z, {-FRONT_STEP}, Enter twice: down to the base.",
                "Press Tab. Add a Mirror modifier: Axis X, tick Clipping."],
         keys=[("N", "sidebar on and off"), ("Shift + A", "add menu"), ("F2", "rename"),
               ("Tab", "Edit Mode on and off"), ("A", "select all"), ("M", "merge menu"), ("G", "move"),
               ("Y", "(while moving) along Y"), ("Enter", "confirm"), ("E", "extrude"),
               ("X", "(while moving) along X"), ("Numpad 3", "side view"), ("Alt + E", "extrude menu"),
               ("2", "edge select"), ("Click", "select"), ("Z", "(while moving) only up and down")],
         note="Spin turns the selection round the 3D cursor, about the axis you are looking along: in the side view "
              "that is X.",
         do=page(6)),
    dict(title="Slats with rounded edges",
         goal="Split the roll into slats, give them thickness and round their edges well. Real wood is never "
              "dead flat or sharp: a slight curve across every slat is what makes it look made, not printed.",
         steps=["Click the roll and press Tab, A, then Alt + M > Faces by Edges: every slat is on its own. Press Tab.",
                "Add Modifier > Generate > Solidify, below the Mirror: Thickness 0.008 m, Offset -1, tick Even "
                "Thickness.",
                "Add Modifier > Generate > Bevel: Amount 0.0025 m, Segments 3, Limit Method Angle; under Shading, "
                "tick Harden Normals.",
                "Right-click the roll > Shade Smooth.",
                "Zoom in on the front (mouse wheel): each slat is rounded along both edges, with a groove between "
                "neighbours."],
         keys=[("Click", "select"), ("Tab", "Edit Mode on and off"), ("A", "select all"), ("Alt + M", "split menu"),
               ("Right-click", "object menu"), ("Mouse wheel", "zoom"),
               ("Shift + N", "(Edit Mode) faces point outwards")],
         note="Slats sticking out past the sides' curve? Their faces point inwards: set Offset to 1, or press Tab, "
              "A, Shift + N.",
         do=page(7)),
    dict(title="A knob",
         goal="A small wooden knob on the front, to lift the roll by: a UV sphere (a ball made of rings, like a "
              "globe), squashed.",
         steps=["Press Shift + A > Mesh > UV Sphere. In its panel (bottom left), set Segments 16, Rings 8, Radius "
                "0.014 m. Press F2: Bread Box Knob.",
                f"In the sidebar (N), Item tab, set Location X {_X}, Y {_Y + KNOB_Y:.3f}, Z {_Z + KNOB_Z:.2f}: on "
                "the upper front slat, sunk a little into it.",
                f"Press Tab, then S, Y, {KNOB_SQUASH}, Enter: flatter front to back. Press Tab.",
                "Right-click > Shade Smooth."],
         keys=[("Shift + A", "add menu"), ("F2", "rename"), ("N", "sidebar on and off"),
               ("Tab", "Edit Mode on and off"), ("S", "scale"), ("Y", "(while scaling) along Y"),
               ("Enter", "confirm"), ("Right-click", "object menu")],
         note="Squashing it in Edit Mode, not Object Mode, keeps the object's scale at 1.",
         do=page(8)),
    dict(title="Wood, and one bread box",
         goal="Light wood for the box and the roll, dark wood for the knob. Then the roll and the knob become "
              "children of the box, so it moves as one.",
         steps=["Click the box. In the Material tab (the red sphere), click New, name it Light Wood and give it a "
                "light brown Base Color.",
                "Click the roll and pick Light Wood with the sphere button left of New.",
                "Click the knob: New, name it Dark Wood, a dark brown.",
                "Click the roll, Shift + click the knob, then Shift + click the box last (so it is active). Press "
                "Ctrl + P (parent) > Object.",
                "Press Z (shading menu) > Material Preview.",
                "Click the box and press G: the roll and the knob follow. Right-click to cancel."],
         keys=[("Shift + A", "add menu"), ("Tab", "Edit Mode on and off"), ("Ctrl + R", "loop cut"),
               ("Ctrl + Shift + B", "bevel vertices"), ("Alt + M", "split menu"),
               ("Shift + click", "add to the selection"), ("Ctrl + P", "parent to the active object"),
               ("Z", "shading menu"), ("G", "move"), ("Right-click", "cancel a move")],
         note="Try a variation: set the box's Solidify Thickness to 0.02 for a chunkier box. One modifier changes "
              "every board at once.",
         do=page(9)),
]
