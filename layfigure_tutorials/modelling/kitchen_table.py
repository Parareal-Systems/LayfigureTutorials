"""A round dining table: three outlines spun round the Z axis with the Screw modifier (the top, a turned column and a
bell-shaped base).

Teaches: drawing an outline from a single vertex with E; rounding corners with a vertex bevel; the Screw modifier
(Steps, Merge); faces inside out (the Face Orientation overlay, Flip, Calculate Order); tracing a reference drawing
with Ctrl + right-click; Subdivision Surface for smooth turns and points close together to keep a shape crisp;
parenting the parts to the top.
"""
import bmesh
import bpy

from . import kit, layout

KEY = "kitchen_table"
TITLE = "A round dining table"
OBJECTS = ["Dining Table", "Dining Table Column", "Dining Table Base"]
DRAWING = "Dining Table Drawing"

TOP = layout.TABLE_HEIGHT          # 0.76 m: the top surface
THICK = 0.035                      # the top's thickness
RADIUS = 0.55                      # 1.1 m across
EDGE = 0.012                       # how far the rim's rounding reaches (the vertex bevel)
UNDER = TOP - THICK
# The outlines, (distance from the middle, height) in metres, in the order they are drawn.
TOP_OUTLINE = [(0.0, UNDER), (0.52, UNDER), (RADIUS, UNDER), (RADIUS, TOP), (0.52, TOP), (0.0, TOP)]
COLUMN = [(0.0, 0.735), (0.075, 0.735), (0.075, 0.712), (0.066, 0.704), (0.045, 0.700), (0.040, 0.682),
          (0.052, 0.657), (0.040, 0.632), (0.034, 0.605), (0.040, 0.450), (0.058, 0.335), (0.073, 0.255),
          (0.070, 0.195), (0.053, 0.163), (0.044, 0.145), (0.060, 0.125), (0.060, 0.095), (0.0, 0.095)]
BASE = [(0.0, 0.125), (0.065, 0.125), (0.076, 0.116), (0.110, 0.088), (0.170, 0.056), (0.240, 0.036),
        (0.288, 0.029), (0.300, 0.025), (0.305, 0.016), (0.305, 0.005), (0.299, 0.0), (0.0, 0.0)]
STEPS = {"Dining Table": 64, "Dining Table Column": 32, "Dining Table Base": 48}

# The drawing: 1.3 x 0.9 m on 10 cm squares, the floor 5 cm above its bottom edge (so the squares line up with the
# heights). Each part in its own colour: the top grey, the column blue, the base green.
SHEET_W, SHEET_H, FLOOR = 1.3, 0.9, -0.40
INK = {"top": (0.35, 0.38, 0.45), "column": (0.10, 0.25, 0.70), "base": (0.10, 0.50, 0.20)}


# -- the pieces ------------------------------------------------------------------------------------------------
def _outline(points, round_corners=()):
    """A chain of edges through `points` in the XZ plane; the vertices numbered in round_corners get a vertex
    bevel (what Ctrl + Shift + B does)."""
    bm = bmesh.new()
    vs = [bm.verts.new((x, 0.0, z)) for x, z in points]
    for a, b in zip(vs, vs[1:]):
        bm.edges.new((a, b))
    if round_corners:
        bmesh.ops.bevel(bm, geom=[vs[i] for i in round_corners], offset=EDGE, segments=4, profile=0.5,
                        affect="VERTICES", clamp_overlap=True)
    return bm


def _spin(o, flip=False):
    """The Screw modifier: the outline turned a full circle round the object's Z axis, the points on the axis
    merged into one."""
    return kit.mod(o, "SCREW", steps=STEPS[o.name], render_steps=STEPS[o.name], use_merge_vertices=True,
                   use_normal_flip=flip)


def _top_builder(stage):
    """The top as it is at the end of page `stage`: 2 the outline, 3 spun, 4 turned the right way out, 8 wood."""
    def build():
        o = kit.mesh_object("Dining Table", _outline(TOP_OUTLINE, round_corners=(2, 3)), kit.collection("Kitchen"))
        layout.place(o, layout.KITCHEN, "Dining Table")
        if stage >= 3:
            _spin(o, flip=stage >= 4)          # drawn bottom first, its faces come out inside out until page 4
        if stage >= 8:
            kit.paint(o, "Wood")
        return o
    return build


def _part_builder(name, points, top, stage):
    """The column or the base, a child of the top: its traced outline, spun and smoothed (Subdivision Surface)."""
    def build():
        o = kit.mesh_object(name, _outline(points), kit.collection("Kitchen"), parent=top)
        _spin(o)
        if name == "Dining Table Base" or stage >= 6:
            kit.mod(o, "SUBSURF", levels=2, render_levels=2)
        if stage >= 8:
            kit.paint(o, "Wood")
        return o
    return build


def _column(top, stage):
    return kit.put("Dining Table Column", _part_builder("Dining Table Column", COLUMN, top, stage))


def _base(top, stage):
    return kit.put("Dining Table Base", _part_builder("Dining Table Base", BASE, top, stage))


def page(stage):
    """Do It for Me for page `stage`: the pieces it changes built again, the ones it only needs made if missing."""
    def do():
        if stage <= 4 or stage == 8:
            top = kit.put("Dining Table", _top_builder(stage))
        else:
            top = kit.need("Dining Table", _top_builder(4))
        if stage in (5, 6):
            kit.show(_column(top, stage))
            return
        if stage == 7:
            col = kit.need("Dining Table Column", _part_builder("Dining Table Column", COLUMN, top, 6))
            kit.show(top, col, _base(top, stage))
            return
        if stage == 8:
            col, base = _column(top, stage), _base(top, stage)
            _hide_drawing()
            kit.show(top, col, base)
            return
        kit.show(top, mode="EDIT" if stage == 2 else None)       # (page 2 ends in Edit Mode, the outline drawn)
    return do


def _hide_drawing():
    o = bpy.data.objects.get(DRAWING)
    if kit.mine(o):
        kit.hide(o)


def final():
    top = kit.need("Dining Table", _top_builder(8))
    col = kit.need("Dining Table Column", _part_builder("Dining Table Column", COLUMN, top, 8))
    base = kit.need("Dining Table Base", _part_builder("Dining Table Base", BASE, top, 8))
    return [top, col, base]


# -- the drawing to trace ----------------------------------------------------------------------------------------
def _drawing_image():
    """The table from the front on 10 cm squares: the whole shape faint, the right half's outlines strong, with a
    dot on every point to click (the top grey, the column blue, the base green)."""
    c = kit.Canvas(SHEET_W, SHEET_H, px_per_m=900)
    c.grid(0.1)
    c.line([(-SHEET_W / 2, FLOOR), (SHEET_W / 2, FLOOR)], width=0.004, colour=(0.45, 0.45, 0.45))
    c.line([(0, FLOOR - 0.04), (0, SHEET_H / 2)], width=0.002, colour=(0.80, 0.25, 0.25))     # the middle
    parts = (("top", TOP_OUTLINE), ("column", COLUMN), ("base", BASE))
    for _part, pts in parts:
        shape = [(x, z + FLOOR) for x, z in pts]
        c.fill(shape + [(-x, y) for x, y in reversed(shape)], colour=(0.85, 0.87, 0.91))
    for part, pts in parts:
        shape = [(x, z + FLOOR) for x, z in pts]
        c.line(shape, width=0.003, colour=INK[part])
        for p in shape:
            c.circle(p, 0.0045, width=0.001, colour=INK[part], fill=INK[part])
    return c.image(DRAWING)


def show_drawing():
    """The drawing as a reference image, standing where the table goes, seen from the front (Numpad 1)."""
    x, y, z, _t = layout.KITCHEN["Dining Table"]
    o = kit.reference(DRAWING, _drawing_image(), SHEET_W, location=(x, y, z - FLOOR))
    kit.say("The drawing stands where the table goes: press Numpad 1 for the front view. Its squares are 10 cm. "
            "The dots are the points to click: grey for the top, blue for the column, green for the base. The red "
            "line is the middle of the table.")
    return o


# -- the check -----------------------------------------------------------------------------------------------------
def _volume(o):
    """Signed volume of the evaluated mesh: above zero when its faces point outwards."""
    dg = bpy.context.evaluated_depsgraph_get()
    ev = o.evaluated_get(dg)
    me = ev.to_mesh()
    me.calc_loop_triangles()
    v = 0.0
    for t in me.loop_triangles:
        a, b, c = (me.vertices[i].co for i in t.vertices)
        v += a.dot(b.cross(c)) / 6
    ev.to_mesh_clear()
    return v


def check():
    top, col, base = (bpy.data.objects[n] for n in OBJECTS)
    assert [m.type for m in top.modifiers] == ["SCREW"], [m.type for m in top.modifiers]
    for o in (col, base):
        assert [m.type for m in o.modifiers] == ["SCREW", "SUBSURF"], (o.name, [m.type for m in o.modifiers])
        assert o.parent == top, o.name
    for o in (top, col, base):
        m = o.modifiers["Screw"]
        assert m.use_merge_vertices, o.name
        assert _volume(o) > 0, f"{o.name}: faces point inwards"
        assert [s.material.name for s in o.material_slots] == ["Wood"], o.name
    lo, hi = kit.bounds([top, col, base])
    size = hi - lo
    x, y, _z, _t = layout.KITCHEN["Dining Table"]
    assert abs(size.x - 2 * RADIUS) < 0.005 and abs(size.y - 2 * RADIUS) < 0.01, size
    assert abs(hi.z - TOP) < 1e-3 and abs(lo.z) < 1e-3, (lo.z, hi.z)              # on the floor, top 76 cm up
    assert abs((lo.x + hi.x) / 2 - x) < 0.005 and abs((lo.y + hi.y) / 2 - y) < 0.01
    clo, chi = kit.bounds([col])
    blo, bhi = kit.bounds([base])
    assert chi.z > UNDER and clo.z < bhi.z, "the column must reach the top and go into the base"
    assert bhi.x - blo.x > 0.55, "the base is wide enough to stand on"
    tlo, _thi = kit.bounds([top])
    assert abs(tlo.z - UNDER) < 1e-3, tlo.z


DRAW = [("Show the Table Drawing", "IMAGE_REFERENCE", show_drawing)]

PAGES = [
    dict(title="What you will make",
         goal="A round pedestal table for the kitchen: a top 1.1 m across and 76 cm high, a turned column and a "
              "bell-shaped base. You draw half of each part's outline, and the Screw modifier spins it round, the "
              "way a lathe turns wood.",
         steps=["Press Ctrl + N > General (File > New > General) for a new file, or keep your kitchen. The table "
                "goes in front of the worktop, at X 0.55, Y -0.45.",
                "Click the default cube, if there is one, press X (delete) and click Delete.",
                "Look around: middle mouse drag to orbit, Shift + middle mouse drag to pan, mouse wheel to zoom. "
                "Numpad . zooms in on what is selected.",
                "Press Numpad 1 (front view): you draw the outlines from the front."],
         keys=[("Ctrl + N", "new file"), ("Click", "select"), ("X", "delete"), ("Middle mouse drag", "orbit the view"),
               ("Shift + middle mouse drag", "pan the view"), ("Mouse wheel", "zoom"),
               ("Numpad .", "zoom to the selection"), ("Numpad 1", "front view"), ("Ctrl + Z", "undo")],
         note="On every page, Do It for Me jumps to the end of that page, so you can start anywhere. An object of "
              "yours with the same name is kept (renamed and hidden). Ctrl + Z undoes a Do It for Me."),
    dict(title="The top's outline",
         goal="Draw half of the top, seen from the front: out along the underside, up the rim, back along the top. "
              "You start from a single point and pull the line out of it with Extrude.",
         steps=["Press Shift + A (the Add menu) > Mesh > Plane. Press N (the sidebar) and, in its Item tab, set "
                "Location X 0.55, Y -0.45, Z 0. Press F2 (rename), type Dining Table and press Enter.",
                "Press Tab (Edit Mode on and off) and A (select all). Press M (merge) > At Center: the four corners "
                "become one point, in the middle, on the floor. Press 1 (vertex select).",
                "Press Numpad 1 (front view). Move the point up to the underside of the top: press G (move), "
                "Z (only up and down), type 0.725 and press Enter.",
                "Out along the underside: press E (extrude), X (only along X), type 0.52, Enter. Then E, X, 0.03, "
                "Enter: this short step keeps the rim's soft shading to a thin ring.",
                "Up the rim: E, Z, 0.035, Enter. Back along the top: E, X, -0.03, Enter, then E, X, -0.52, Enter. "
                "You end on the middle again, 3.5 cm higher.",
                "Round the rim: click the outer bottom corner, Shift + click the outer top corner. Press "
                "Ctrl + Shift + B (bevel vertices), type 0.012, press Enter. In the Bevel panel (bottom left), set "
                "Segments to 4."],
         keys=[("Shift + A", "add menu"), ("N", "sidebar on and off"), ("F2", "rename"), ("Enter", "confirm"),
               ("Tab", "Edit Mode on and off"), ("A", "select all"), ("M", "merge menu"), ("1", "vertex select"),
               ("Numpad 1", "front view"), ("G", "move"), ("Z", "(while moving) only up and down"),
               ("E", "extrude"), ("X", "(while moving) only along X"), ("Click", "select"),
               ("Shift + click", "add to the selection"), ("Ctrl + Shift + B", "bevel vertices")],
         note="Not sure where the points go? Show the Table Drawing (below) puts up the whole table on 10 cm "
              "squares: the top's points are its grey dots.",
         actions=DRAW,
         mode="EDIT",
         do=page(2)),
    dict(title="Spin it round: the Screw modifier",
         goal="The Screw modifier turns the outline a full circle round the object's Z axis and fills in the "
              "surface it sweeps: the top, solid and round. Merge welds the points on the axis into one.",
         steps=["Press Tab to go back to Object Mode.",
                "In the Properties editor (bottom right), open the Modifier tab (the blue wrench). Click Add "
                "Modifier > Generate > Screw.",
                "Leave Angle at 360 and Screw at 0 m: a Screw distance would make a spiral, like a spring. Check "
                "that Axis is Z.",
                "Set Steps Viewport 64 and Render 64: the number of slices round the circle.",
                "Tick Merge and leave its distance at 0.01 m.",
                "Middle mouse drag to orbit round the top. It looks right, but Solid view lights both sides of a "
                "face alike: the next page checks which way the faces point."],
         keys=[("Tab", "back to Object Mode"), ("Middle mouse drag", "orbit the view")],
         note="The Screw spins round the object's own Z axis, through its origin (the small orange dot). That is "
              "why the outline started from a point at the object's centre.",
         do=page(3)),
    dict(title="Inside out? Turn the faces round",
         goal="Every face has a front and a back. Drawn from the bottom up, the top has come out with its faces "
              "pointing inwards: it shades wrongly, and Solidify, cloth and renders get it wrong too.",
         steps=["At the top right of the 3D view, open the Viewport Overlays menu (the small arrow beside the two "
                "overlapping circles). Under Geometry, tick Face Orientation.",
                "Faces seen from behind show red; faces seen from the front keep their usual colour. The top is "
                "red: its faces point inwards.",
                "In the Screw modifier, open Normals (the way the faces point) and tick Flip. The red is gone.",
                "Untick Face Orientation again, or leave it on while you make the rest of the table."],
         keys=[("A", "select all"), ("Shift + N", "(Edit Mode) faces point outwards")],
         note="On an ordinary mesh, the fix is in Edit Mode: press A to select everything, then Shift + N "
              "(Mesh > Normals > Recalculate Outside). It turns every face to point outwards.",
         do=page(4)),
    dict(title="The column: trace the drawing",
         goal="The column is turned like a stair baluster: a collar under the top, a bead, a slim neck and a fat "
              "belly. Trace its outline from a drawing of the table, from the top down, then spin it.",
         steps=["Click Show the Table Drawing (below): a drawing on 10 cm squares stands where the table goes. Press "
                "Numpad 1 (front view). The column's points are the blue dots; the red line is the middle.",
                "Click the top and press Shift + S (snap menu) > Cursor to Selected. The 3D cursor, where new "
                "objects appear, moves to the table's middle, on the floor.",
                "Press Shift + A > Mesh > Plane, then F2 and name it Dining Table Column. Press Tab, A, then "
                "M > At Center. Move the point onto the top blue dot: G, Z, 0.735, Enter.",
                "Ctrl + right-click each blue dot in turn, from the top down: each click adds a point joined to the "
                "last one. End on the red line at the bottom, 18 points in all. Zoom in to click accurately.",
                "Press Tab for Object Mode. Add Modifier > Generate > Screw: Steps Viewport 32, Render 32, tick "
                "Merge. Drawn from the top down, its faces already point outwards.",
                "Make it part of the table: with the column selected, Shift + click the top, so the top is the "
                "active one (selected last). Press Ctrl + P (parent) > Object."],
         keys=[("Numpad 1", "front view"), ("Click", "select"), ("Shift + S", "snap menu"),
               ("Shift + A", "add menu"), ("F2", "rename"), ("Tab", "Edit Mode on and off"), ("A", "select all"),
               ("M", "merge menu"), ("G", "move"), ("Z", "(while moving) only up and down"), ("Enter", "confirm"),
               ("Ctrl + right-click", "add a point, joined on"), ("Mouse wheel", "zoom"),
               ("Shift + click", "add to the selection"), ("Ctrl + P", "parent to the active object"),
               ("Ctrl + Z", "undo")],
         note="Clicked in the wrong place? Ctrl + Z takes back the last click, or press G to move the selected "
              "point.",
         actions=DRAW,
         do=page(5)),
    dict(title="Smooth turns: Subdivision Surface",
         goal="The column is made of straight pieces, and it shows. Subdivision Surface rounds every corner of "
              "the mesh into a smooth curve, like turned wood.",
         steps=["Click the column and press Ctrl + 2 (Modifier tab > Add Modifier > Generate > Subdivision "
                "Surface). It goes below the Screw: the Screw makes the surface, then Subdivision smooths it.",
                "Make sure Levels Viewport is 2 and Render is 2.",
                "Compare: click the screen icon in the modifier's header to switch it off, then on again."],
         keys=[("Click", "select"), ("Ctrl + 2", "add Subdivision Surface, level 2")],
         note="Subdivision pulls points in a little, so the column comes out softer than you drew it. Where you "
              "want a crisp ring, put two points close together, like the collar under the top: the closer they "
              "are, the sharper it stays.",
         do=page(6)),
    dict(title="The base",
         goal="The base is a low bell, 61 cm across, wide enough for the table to stand firm: one more traced "
              "outline, spun and smoothed.",
         steps=["The 3D cursor should still be in the table's middle. If not, click the top and press Shift + S > "
                "Cursor to Selected.",
                "Press Shift + A > Mesh > Plane, then F2 and name it Dining Table Base. Press Tab, A, then "
                "M > At Center.",
                "Press Numpad 1 (front view). Press G, Z, type 0.125 and press Enter: the point sits on the base's "
                "top green dot.",
                "Ctrl + right-click the green dots in turn, out and down, ending on the red line on the floor: 12 "
                "points.",
                "Press Tab. Add a Screw (Steps Viewport and Render 48, tick Merge). Press Ctrl + 2 for a "
                "Subdivision Surface (Levels Viewport 2, Render 2).",
                "With the base selected, Shift + click the top and press Ctrl + P > Object."],
         keys=[("Click", "select"), ("Shift + S", "snap menu"), ("Shift + A", "add menu"), ("F2", "rename"),
               ("Tab", "Edit Mode on and off"), ("A", "select all"), ("M", "merge menu"), ("Numpad 1", "front view"),
               ("G", "move"), ("Z", "(while moving) only up and down"), ("Enter", "confirm"),
               ("Ctrl + right-click", "add a point, joined on"), ("Ctrl + 2", "add Subdivision Surface, level 2"),
               ("Shift + click", "add to the selection"), ("Ctrl + P", "parent to the active object")],
         note="Check the column and the base with Face Orientation too: if one shows red, tick Flip in its Screw "
              "modifier, as for the top.",
         actions=DRAW,
         do=page(7)),
    dict(title="Wood, and one table",
         goal="Give all three parts the same wood and put the drawing away. The column and the base are children "
              "of the top now: move the top and the whole table follows.",
         steps=["Click the top. In the Properties editor, open the Material tab (the red sphere, at the bottom of "
                "the tabs). Click New, name the material Wood and make its Base Color a warm brown.",
                "Click the column. In the Material tab, click the sphere button left of New and pick Wood. Do the "
                "same for the base.",
                "Hide the drawing: in the Outliner (top right), click the eye beside Dining Table Drawing.",
                "Hover over the 3D view, press Z (shading menu) and pick Material Preview.",
                "Click the top and press G (move): the whole table moves. Right-click to cancel the move."],
         keys=[("Shift + A", "add menu"), ("Tab", "Edit Mode on and off"), ("E", "extrude"), ("G", "move"),
               ("Ctrl + right-click", "add a point, joined on"), ("Shift + S", "snap menu"),
               ("Ctrl + 2", "add Subdivision Surface, level 2"), ("Ctrl + P", "parent to the active object"),
               ("Z", "shading menu"), ("Right-click", "cancel a move")],
         note="Try a variation: set the top's Screw Steps (Viewport and Render) to 8 and the top becomes an "
              "octagon; 4 makes a square, set on its corner. Set them back to 64 for a round table.",
         do=page(8)),
]
